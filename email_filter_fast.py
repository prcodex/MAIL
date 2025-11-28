#!/usr/bin/env python3
"""
Email Filter Builder - Fast Version with Time Frame Options
"""

from flask import Flask, render_template_string, jsonify, request
import sqlite3
import json
import os
import imaplib
import email
from email.header import decode_header
import email.utils
from datetime import datetime, timedelta
from bs4 import BeautifulSoup

app = Flask(__name__)

def decode_mime_header(header):
    """Decode MIME encoded headers"""
    if not header:
        return ""
    
    decoded_parts = []
    for part, encoding in decode_header(header):
        if isinstance(part, bytes):
            try:
                if encoding:
                    decoded_parts.append(part.decode(encoding))
                else:
                    decoded_parts.append(part.decode('utf-8', errors='ignore'))
            except:
                decoded_parts.append(str(part))
        else:
            decoded_parts.append(str(part))
    
    return ' '.join(decoded_parts)

def extract_body_text(msg):
    """Extract plain text from email"""
    body_text = ""
    
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            
            if content_type == "text/plain":
                try:
                    body_text += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                except:
                    pass
            elif content_type == "text/html" and not body_text:
                try:
                    html = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                    soup = BeautifulSoup(html, 'html.parser')
                    body_text = soup.get_text(separator=' ', strip=True)
                except:
                    pass
    else:
        try:
            body_text = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
        except:
            body_text = str(msg.get_payload())
    
    return body_text

def check_body_filter(body_text, body_config):
    """Check if body text matches filter configuration"""
    if not body_config.get('enabled'):
        return True
    
    body_lower = body_text.lower()
    logic = body_config.get('logic', 'AND')
    
    # Check each group
    group_results = []
    for group in body_config.get('groups', []):
        group_logic = group.get('logic', 'AND')
        condition_results = []
        
        for condition in group.get('conditions', []):
            value = condition.get('value', '').lower()
            if not value:
                continue
            
            if condition['operator'] == 'contains':
                result = value in body_lower
            elif condition['operator'] == 'not_contains':
                result = value not in body_lower
            elif condition['operator'] == 'equals':
                result = value == body_lower
            elif condition['operator'] == 'starts_with':
                result = body_lower.startswith(value)
            elif condition['operator'] == 'ends_with':
                result = body_lower.endswith(value)
            else:
                result = False
            
            condition_results.append(result)
        
        if condition_results:
            if group_logic == 'AND':
                group_results.append(all(condition_results))
            else:  # OR
                group_results.append(any(condition_results))
    
    if not group_results:
        return True
    
    if logic == 'AND':
        return all(group_results)
    else:  # OR
        return any(group_results)

def get_time_range_days(time_range):
    """Convert time range string to days"""
    ranges = {
        'last_hour': 0.04,  # ~1 hour
        'last_24h': 1,
        'last_3d': 3,
        'last_7d': 7,
        'last_14d': 14,
        'last_30d': 30,
        'last_60d': 60,
        'all': 365
    }
    return ranges.get(time_range, 1)

def fetch_gmail_emails(filter_config):
    """Fast fetch with time range"""
    print(f"Fetching from Gmail with time range: {filter_config.get('time_range', 'last_24h')}")
    results = []
    
    try:
        # Connect to Gmail
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login("prjfiles@gmail.com", "kwgfutaxitoesvlz")
        mail.select("inbox")
        
        # Get time range
        days = get_time_range_days(filter_config.get('time_range', 'last_24h'))
        since_date = (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")
        
        # Build SIMPLE IMAP query
        search_query = f'(SINCE {since_date})'
        
        # Add sender filter if very specific
        if filter_config.get('sender', {}).get('enabled'):
            sender_terms = []
            for group in filter_config['sender'].get('groups', []):
                for condition in group.get('conditions', []):
                    if condition.get('value'):
                        # Use the value for IMAP search
                        sender_terms.append(condition['value'])
                        break  # Just use first one for IMAP
            
            if sender_terms:
                # Use the sender term directly (works for domains like gs.com)
                search_query = f'(FROM "{sender_terms[0]}" SINCE {since_date})'
        
        print(f"IMAP Query: {search_query}")
        
        # Search emails
        status, messages = mail.search(None, search_query)
        
        if status == "OK" and messages[0]:
            email_ids = messages[0].split()
            print(f"Found {len(email_ids)} emails in time range")
            
            # Limit based on time range
            if days <= 1:
                max_emails = 50  # For recent queries, check fewer emails
            elif days <= 7:
                max_emails = 100
            else:
                max_emails = 200
            
            # Get latest emails
            email_ids = sorted(email_ids, reverse=True)[:max_emails]
            
            # Process emails
            processed = 0
            matched = 0
            for num in email_ids:
                try:
                    # Quick fetch of headers first
                    status, header_data = mail.fetch(num, "(BODY[HEADER.FIELDS (FROM SUBJECT DATE)])")
                    
                    if status != "OK":
                        continue
                    
                    # Parse headers
                    header_msg = email.message_from_bytes(header_data[0][1])
                    subject = decode_mime_header(header_msg["Subject"]) or ""
                    sender = decode_mime_header(header_msg["From"]) or ""
                    
                    # Debug log for Goldman emails
                    if 'gs.com' in sender.lower() or 'goldman' in sender.lower():
                        print(f"  Found GS email: {sender[:50]}")
                    
                    # Quick pre-filter based on headers
                    quick_match = True
                    
                    # Quick sender check - be more flexible
                    if filter_config.get('sender', {}).get('enabled'):
                        sender_match = False
                        sender_lower = sender.lower()
                        for group in filter_config['sender'].get('groups', []):
                            for condition in group.get('conditions', []):
                                value = condition.get('value', '').lower()
                                if value:
                                    # Check if the value appears anywhere in the sender field
                                    if value in sender_lower:
                                        sender_match = True
                                        break
                            if sender_match:
                                break
                        if not sender_match:
                            quick_match = False
                    
                    # Quick subject check
                    if quick_match and filter_config.get('subject', {}).get('enabled'):
                        subject_match = False
                        subject_lower = subject.lower()
                        for group in filter_config['subject'].get('groups', []):
                            for condition in group.get('conditions', []):
                                value = condition.get('value', '').lower()
                                if value and value in subject_lower:
                                    subject_match = True
                                    break
                            if subject_match:
                                break
                        if not subject_match:
                            quick_match = False
                    
                    # Skip if doesn't match headers
                    if not quick_match:
                        continue
                    
                    # Now fetch full email if needed for body filter
                    if filter_config.get('body', {}).get('enabled'):
                        status, msg_data = mail.fetch(num, "(RFC822)")
                        if status != "OK":
                            continue
                        
                        raw_email = msg_data[0][1]
                        msg = email.message_from_bytes(raw_email)
                        body_text = extract_body_text(msg)
                        
                        if not check_body_filter(body_text, filter_config['body']):
                            continue
                    
                    # Parse full details
                    date_tuple = email.utils.parsedate_tz(header_msg["Date"])
                    if date_tuple:
                        local_date = datetime.fromtimestamp(email.utils.mktime_tz(date_tuple))
                        date_str = local_date.strftime('%Y-%m-%d %H:%M')
                    else:
                        date_str = datetime.now().strftime('%Y-%m-%d %H:%M')
                    
                    # Extract sender details
                    if '<' in sender and '>' in sender:
                        sender_name = sender.split('<')[0].strip()
                        sender_email = sender.split('<')[1].replace('>', '').strip()
                    else:
                        sender_name = sender
                        sender_email = sender
                    
                    # Determine matches
                    matches = []
                    if filter_config.get('sender', {}).get('enabled'):
                        matches.append('Sender')
                    if filter_config.get('subject', {}).get('enabled'):
                        matches.append('Subject')
                    if filter_config.get('body', {}).get('enabled'):
                        matches.append('Body')
                    
                    results.append({
                        'subject': subject[:60],
                        'sender': f"{sender_name[:30]} <{sender_email}>",
                        'date': date_str,
                        'matches': matches,
                        'source': 'Gmail'
                    })
                    
                    processed += 1
                    if processed >= 20:
                        break
                
                except Exception as e:
                    print(f"  Error processing email: {e}")
                    continue
        
        mail.logout()
        
    except Exception as e:
        print(f"Gmail error: {e}")
        import traceback
        traceback.print_exc()
    
    print(f"Returning {len(results)} results")
    return results

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Email Filter Builder - Fast</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: -apple-system, sans-serif; 
            background: #f5f5f5;
            display: flex;
            height: 100vh;
        }
        
        /* Main container */
        .main-content {
            flex: 1;
            display: flex;
            flex-direction: column;
            margin-left: 300px;
        }
        
        /* Sidebar for saved filters */
        .sidebar {
            position: fixed;
            left: 0;
            top: 0;
            width: 300px;
            height: 100vh;
            background: white;
            border-right: 1px solid #e0e0e0;
            display: flex;
            flex-direction: column;
            z-index: 100;
        }
        
        .sidebar-header {
            padding: 20px;
            border-bottom: 1px solid #e0e0e0;
            background: #f8f9fa;
        }
        
        .sidebar-content {
            flex: 1;
            overflow-y: auto;
            padding: 15px;
        }
        
        .saved-filter-item {
            background: #f8f9fa;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            padding: 12px;
            margin-bottom: 12px;
            cursor: pointer;
            transition: all 0.2s;
        }
        
        .saved-filter-item:hover {
            background: #e9ecef;
            transform: translateX(5px);
        }
        
        .saved-filter-item.active {
            background: #007bff;
            color: white;
            border-color: #007bff;
        }
        
        /* Header */
        .header {
            background: white;
            padding: 20px 30px;
            border-bottom: 2px solid #e0e0e0;
        }
        
        .container {
            flex: 1;
            padding: 20px;
            overflow-y: auto;
        }
        
        /* Time Range Selector */
        .time-range-section {
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        
        .time-range-header {
            display: flex;
            align-items: center;
            margin-bottom: 15px;
        }
        
        .time-range-title {
            font-size: 18px;
            font-weight: 600;
            color: #333;
            margin-right: 15px;
        }
        
        .time-range-buttons {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        
        .time-btn {
            padding: 8px 15px;
            border: 1px solid #ddd;
            background: white;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.2s;
            font-size: 14px;
        }
        
        .time-btn:hover {
            background: #f8f9fa;
        }
        
        .time-btn.active {
            background: #007bff;
            color: white;
            border-color: #007bff;
        }
        
        .time-btn .icon {
            margin-right: 5px;
        }
        
        /* Filter sections */
        .filter-section {
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        
        .section-header {
            display: flex;
            align-items: center;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        .section-title {
            font-size: 18px;
            font-weight: 600;
            color: #333;
            margin-right: 15px;
        }
        
        .toggle-switch {
            position: relative;
            width: 50px;
            height: 24px;
            margin-right: 15px;
        }
        
        .toggle-switch input {
            opacity: 0;
            width: 0;
            height: 0;
        }
        
        .slider {
            position: absolute;
            cursor: pointer;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-color: #ccc;
            transition: .4s;
            border-radius: 34px;
        }
        
        .slider:before {
            position: absolute;
            content: "";
            height: 18px;
            width: 18px;
            left: 3px;
            bottom: 3px;
            background-color: white;
            transition: .4s;
            border-radius: 50%;
        }
        
        input:checked + .slider {
            background-color: #2196F3;
        }
        
        input:checked + .slider:before {
            transform: translateX(26px);
        }
        
        .logic-selector {
            display: flex;
            gap: 10px;
            align-items: center;
            margin-left: auto;
        }
        
        .logic-btn {
            padding: 5px 12px;
            border: 1px solid #ddd;
            background: white;
            border-radius: 5px;
            cursor: pointer;
            transition: all 0.2s;
        }
        
        .logic-btn.active {
            background: #007bff;
            color: white;
            border-color: #007bff;
        }
        
        /* Condition groups */
        .condition-group {
            background: #f8f9fa;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 15px;
            position: relative;
        }
        
        .group-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }
        
        .remove-group-btn {
            position: absolute;
            right: 10px;
            top: 10px;
            background: #dc3545;
            color: white;
            border: none;
            border-radius: 50%;
            width: 24px;
            height: 24px;
            cursor: pointer;
            font-size: 16px;
            line-height: 1;
        }
        
        /* Conditions */
        .condition {
            display: flex;
            gap: 10px;
            margin-bottom: 10px;
            align-items: center;
        }
        
        .condition select,
        .condition input {
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 5px;
        }
        
        .condition input {
            flex: 1;
        }
        
        .remove-btn {
            background: #dc3545;
            color: white;
            border: none;
            padding: 5px 10px;
            border-radius: 5px;
            cursor: pointer;
        }
        
        .add-condition-btn,
        .add-group-btn {
            background: #28a745;
            color: white;
            border: none;
            padding: 8px 15px;
            border-radius: 5px;
            cursor: pointer;
            margin-right: 10px;
        }
        
        /* Controls */
        .controls {
            display: flex;
            gap: 15px;
            margin-top: 20px;
        }
        
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            cursor: pointer;
            transition: all 0.2s;
        }
        
        .btn-primary {
            background: #007bff;
            color: white;
        }
        
        .btn-success {
            background: #28a745;
            color: white;
        }
        
        .btn-warning {
            background: #ffc107;
            color: #333;
        }
        
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        
        /* Results */
        .results {
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-top: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
            max-height: 400px;
            overflow-y: auto;
        }
        
        .result-item {
            padding: 12px;
            border-bottom: 1px solid #e0e0e0;
            display: flex;
            justify-content: space-between;
        }
        
        .result-item:last-child {
            border-bottom: none;
        }
        
        .result-subject {
            font-weight: 600;
            color: #333;
        }
        
        .result-sender {
            color: #666;
            font-size: 14px;
            margin-top: 5px;
        }
        
        .result-meta {
            text-align: right;
            font-size: 14px;
            color: #999;
        }
        
        .result-matches {
            background: #28a745;
            color: white;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 12px;
            margin-top: 5px;
        }
        
        .disabled {
            opacity: 0.5;
            pointer-events: none;
        }
        
        /* Loading */
        .loading {
            text-align: center;
            padding: 20px;
            color: #666;
        }
        
        .spinner {
            border: 3px solid #f3f3f3;
            border-top: 3px solid #3498db;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 20px auto;
        }
        
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        
        /* Stats */
        .stats-bar {
            background: #17a2b8;
            color: white;
            padding: 10px 20px;
            border-radius: 8px;
            margin-top: 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .stat-item {
            display: flex;
            align-items: center;
            gap: 10px;
        }
    </style>
</head>
<body>
    <!-- Sidebar -->
    <div class="sidebar">
        <div class="sidebar-header">
            <h3>📚 Saved Filters</h3>
        </div>
        <div class="sidebar-content" id="savedFiltersList">
            <!-- Saved filters will be loaded here -->
        </div>
    </div>
    
    <!-- Main content -->
    <div class="main-content">
        <div class="header">
            <h1>📧 Email Filter Builder - Fast Mode</h1>
            <p style="margin-top: 10px; color: #666;">Optimized for speed with time range selection</p>
        </div>
        
        <div class="container">
            <!-- Time Range Selector -->
            <div class="time-range-section">
                <div class="time-range-header">
                    <span class="icon">⏰</span>
                    <span class="time-range-title">Time Range</span>
                </div>
                <div class="time-range-buttons">
                    <button class="time-btn" data-range="last_hour">
                        <span class="icon">⚡</span>Last Hour
                    </button>
                    <button class="time-btn active" data-range="last_24h">
                        <span class="icon">📅</span>Last 24 Hours
                    </button>
                    <button class="time-btn" data-range="last_3d">
                        <span class="icon">📆</span>Last 3 Days
                    </button>
                    <button class="time-btn" data-range="last_7d">
                        <span class="icon">📊</span>Last 7 Days
                    </button>
                    <button class="time-btn" data-range="last_14d">
                        <span class="icon">📈</span>Last 2 Weeks
                    </button>
                    <button class="time-btn" data-range="last_30d">
                        <span class="icon">📉</span>Last 30 Days
                    </button>
                    <button class="time-btn" data-range="last_60d">
                        <span class="icon">📋</span>Last 60 Days
                    </button>
                    <button class="time-btn" data-range="all">
                        <span class="icon">🗂️</span>All Time
                    </button>
                </div>
            </div>
            
            <!-- Sender Filter -->
            <div class="filter-section">
                <div class="section-header">
                    <span class="icon">👤</span>
                    <span class="section-title">Sender Filter</span>
                    <label class="toggle-switch">
                        <input type="checkbox" id="senderToggle" checked>
                        <span class="slider"></span>
                    </label>
                    <div class="logic-selector">
                        <span>Match</span>
                        <button class="logic-btn active" data-section="sender" data-logic="OR">ANY group (OR)</button>
                        <button class="logic-btn" data-section="sender" data-logic="AND">ALL groups (AND)</button>
                    </div>
                </div>
                <div id="senderGroups"></div>
                <button class="add-group-btn" onclick="addGroup('sender')">+ Add Group</button>
            </div>
            
            <!-- Subject Filter -->
            <div class="filter-section">
                <div class="section-header">
                    <span class="icon">📝</span>
                    <span class="section-title">Subject Filter</span>
                    <label class="toggle-switch">
                        <input type="checkbox" id="subjectToggle" checked>
                        <span class="slider"></span>
                    </label>
                    <div class="logic-selector">
                        <span>Match</span>
                        <button class="logic-btn active" data-section="subject" data-logic="OR">ANY group (OR)</button>
                        <button class="logic-btn" data-section="subject" data-logic="AND">ALL groups (AND)</button>
                    </div>
                </div>
                <div id="subjectGroups"></div>
                <button class="add-group-btn" onclick="addGroup('subject')">+ Add Group</button>
            </div>
            
            <!-- Body Filter -->
            <div class="filter-section">
                <div class="section-header">
                    <span class="icon">📄</span>
                    <span class="section-title">Body Content Filter</span>
                    <label class="toggle-switch">
                        <input type="checkbox" id="bodyToggle">
                        <span class="slider"></span>
                    </label>
                    <div class="logic-selector">
                        <span>Match</span>
                        <button class="logic-btn active" data-section="body" data-logic="OR">ANY group (OR)</button>
                        <button class="logic-btn" data-section="body" data-logic="AND">ALL groups (AND)</button>
                    </div>
                </div>
                <div id="bodyGroups"></div>
                <button class="add-group-btn" onclick="addGroup('body')">+ Add Group</button>
            </div>
            
            <!-- Controls -->
            <div class="controls">
                <button class="btn btn-primary" onclick="testWithGmail()">
                    <span class="icon">📮</span>Test with Gmail
                </button>
                <button class="btn btn-success" onclick="testWithDatabase()">
                    <span class="icon">💾</span>Test with Database
                </button>
                <button class="btn btn-warning" onclick="saveFilter()">
                    <span class="icon">💾</span>Save Filter
                </button>
            </div>
            
            <!-- Stats Bar -->
            <div class="stats-bar" id="statsBar" style="display: none;">
                <div class="stat-item">
                    <span>⏱️ Search Time:</span>
                    <strong id="searchTime">0s</strong>
                </div>
                <div class="stat-item">
                    <span>📧 Emails Checked:</span>
                    <strong id="emailsChecked">0</strong>
                </div>
                <div class="stat-item">
                    <span>✅ Matches Found:</span>
                    <strong id="matchesFound">0</strong>
                </div>
            </div>
            
            <!-- Results -->
            <div class="results" id="results" style="display: none;">
                <h3>📊 Results</h3>
                <div id="resultsList"></div>
            </div>
        </div>
    </div>
    
    <!-- Save Modal -->
    <div class="save-modal" id="saveModal" style="display: none; position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); z-index: 1000; align-items: center; justify-content: center;">
        <div class="modal-content" style="background: white; padding: 30px; border-radius: 12px; width: 400px;">
            <h3>💾 Save Filter</h3>
            <input type="text" id="filterName" placeholder="Filter name (e.g., Brazil Reports)" style="width: 100%; padding: 10px; margin: 10px 0; border: 1px solid #ddd; border-radius: 5px;">
            <input type="text" id="filterDescription" placeholder="Description (optional)" style="width: 100%; padding: 10px; margin: 10px 0; border: 1px solid #ddd; border-radius: 5px;">
            <div style="display: flex; gap: 10px; margin-top: 20px;">
                <button class="btn btn-success" onclick="confirmSave()">Save</button>
                <button class="btn" onclick="closeSaveModal()">Cancel</button>
            </div>
        </div>
    </div>
    
    <script>
        let searchStartTime = null;
        let currentTimeRange = 'last_24h';
        
        // Initialize
        document.addEventListener('DOMContentLoaded', function() {
            // Add initial groups
            addGroup('sender');
            addGroup('subject');
            addGroup('body');
            
            // Setup time range buttons
            document.querySelectorAll('.time-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    document.querySelectorAll('.time-btn').forEach(b => {
                        b.classList.remove('active');
                    });
                    this.classList.add('active');
                    currentTimeRange = this.dataset.range;
                });
            });
            
            // Setup logic buttons
            document.querySelectorAll('.logic-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    const section = this.dataset.section;
                    const logic = this.dataset.logic;
                    
                    document.querySelectorAll(`.logic-btn[data-section="${section}"]`).forEach(b => {
                        b.classList.remove('active');
                    });
                    this.classList.add('active');
                });
            });
            
            // Setup toggle switches
            document.querySelectorAll('.toggle-switch input').forEach(toggle => {
                toggle.addEventListener('change', function() {
                    const section = this.id.replace('Toggle', '');
                    const groupsDiv = document.getElementById(section + 'Groups');
                    const addBtn = groupsDiv.nextElementSibling;
                    
                    if (this.checked) {
                        groupsDiv.classList.remove('disabled');
                        addBtn.classList.remove('disabled');
                    } else {
                        groupsDiv.classList.add('disabled');
                        addBtn.classList.add('disabled');
                    }
                });
            });
            
            // Load saved filters
            loadSavedFilters();
        });
        
        function addGroup(section) {
            const groupsDiv = document.getElementById(section + 'Groups');
            const groupId = Date.now();
            
            const groupHtml = `
                <div class="condition-group" id="group-${groupId}">
                    <button class="remove-group-btn" onclick="removeGroup(${groupId})">×</button>
                    <div class="group-header">
                        <span>Group ${groupsDiv.children.length + 1}</span>
                        <div class="group-logic">
                            <button class="logic-btn active" onclick="setGroupLogic(${groupId}, 'OR')">OR</button>
                            <button class="logic-btn" onclick="setGroupLogic(${groupId}, 'AND')">AND</button>
                        </div>
                    </div>
                    <div class="conditions" id="conditions-${groupId}"></div>
                    <button class="add-condition-btn" onclick="addCondition(${groupId}, '${section}')">+ Add Condition</button>
                </div>
            `;
            
            groupsDiv.insertAdjacentHTML('beforeend', groupHtml);
            
            // Add initial condition
            addCondition(groupId, section);
        }
        
        function removeGroup(groupId) {
            document.getElementById(`group-${groupId}`).remove();
        }
        
        function setGroupLogic(groupId, logic) {
            const group = document.getElementById(`group-${groupId}`);
            group.querySelectorAll('.group-logic .logic-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            event.target.classList.add('active');
        }
        
        function addCondition(groupId, section) {
            const conditionsDiv = document.getElementById(`conditions-${groupId}`);
            const conditionId = Date.now() + Math.random();
            
            let fieldOptions = '';
            if (section === 'sender') {
                fieldOptions = `
                    <option value="sender_name">Name</option>
                    <option value="sender_email">Email</option>
                `;
            } else if (section === 'subject') {
                fieldOptions = `<option value="subject">Subject</option>`;
            } else if (section === 'body') {
                fieldOptions = `<option value="body">Body Text</option>`;
            }
            
            const conditionHtml = `
                <div class="condition" id="condition-${conditionId}">
                    <select>
                        ${fieldOptions}
                    </select>
                    <select>
                        <option value="contains">contains</option>
                        <option value="not_contains">doesn't contain</option>
                        <option value="equals">equals</option>
                        <option value="starts_with">starts with</option>
                        <option value="ends_with">ends with</option>
                    </select>
                    <input type="text" placeholder="Enter value...">
                    <button class="remove-btn" onclick="removeCondition(${conditionId})">×</button>
                </div>
            `;
            
            conditionsDiv.insertAdjacentHTML('beforeend', conditionHtml);
        }
        
        function removeCondition(conditionId) {
            document.getElementById(`condition-${conditionId}`).remove();
        }
        
        function getFilterConfig() {
            const config = {
                time_range: currentTimeRange,
                sender: {
                    enabled: document.getElementById('senderToggle').checked,
                    logic: document.querySelector('.logic-btn[data-section="sender"].active')?.dataset.logic || 'OR',
                    groups: []
                },
                subject: {
                    enabled: document.getElementById('subjectToggle').checked,
                    logic: document.querySelector('.logic-btn[data-section="subject"].active')?.dataset.logic || 'OR',
                    groups: []
                },
                body: {
                    enabled: document.getElementById('bodyToggle').checked,
                    logic: document.querySelector('.logic-btn[data-section="body"].active')?.dataset.logic || 'OR',
                    groups: []
                }
            };
            
            // Process each section
            ['sender', 'subject', 'body'].forEach(section => {
                const groupsDiv = document.getElementById(section + 'Groups');
                groupsDiv.querySelectorAll('.condition-group').forEach(group => {
                    const groupLogic = group.querySelector('.group-logic .logic-btn.active')?.textContent || 'OR';
                    const conditions = [];
                    
                    group.querySelectorAll('.condition').forEach(condition => {
                        const selects = condition.querySelectorAll('select');
                        const input = condition.querySelector('input');
                        
                        if (input.value) {
                            conditions.push({
                                field: selects[0].value,
                                operator: selects[1].value,
                                value: input.value
                            });
                        }
                    });
                    
                    if (conditions.length > 0) {
                        config[section].groups.push({
                            logic: groupLogic,
                            conditions: conditions
                        });
                    }
                });
            });
            
            return config;
        }
        
        function testWithGmail() {
            searchStartTime = Date.now();
            showLoading();
            const config = getFilterConfig();
            
            fetch('/test_gmail', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(config)
            })
            .then(response => response.json())
            .then(data => {
                displayResults(data.results);
                showStats(data);
            })
            .catch(error => {
                alert('Error testing with Gmail: ' + error);
                hideLoading();
            });
        }
        
        function testWithDatabase() {
            searchStartTime = Date.now();
            showLoading();
            const config = getFilterConfig();
            
            fetch('/test_database', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(config)
            })
            .then(response => response.json())
            .then(data => {
                displayResults(data.results);
                showStats(data);
            })
            .catch(error => {
                alert('Error testing with database: ' + error);
                hideLoading();
            });
        }
        
        function displayResults(results) {
            const resultsDiv = document.getElementById('results');
            const resultsList = document.getElementById('resultsList');
            
            if (!results || results.length === 0) {
                resultsList.innerHTML = '<p>No emails found matching the filter criteria.</p>';
            } else {
                resultsList.innerHTML = results.map(r => `
                    <div class="result-item">
                        <div>
                            <div class="result-subject">${r.subject}</div>
                            <div class="result-sender">${r.sender}</div>
                        </div>
                        <div class="result-meta">
                            <div>${r.date}</div>
                            <div class="result-matches">${r.matches.join(', ')}</div>
                        </div>
                    </div>
                `).join('');
            }
            
            resultsDiv.style.display = 'block';
            hideLoading();
        }
        
        function showStats(data) {
            const searchTime = ((Date.now() - searchStartTime) / 1000).toFixed(1);
            document.getElementById('searchTime').textContent = searchTime + 's';
            document.getElementById('emailsChecked').textContent = data.emails_checked || 'N/A';
            document.getElementById('matchesFound').textContent = data.results?.length || 0;
            document.getElementById('statsBar').style.display = 'flex';
        }
        
        function showLoading() {
            const resultsList = document.getElementById('resultsList');
            resultsList.innerHTML = '<div class="loading"><div class="spinner"></div>Loading...</div>';
            document.getElementById('results').style.display = 'block';
        }
        
        function hideLoading() {
            // Loading is replaced by results
        }
        
        function loadSavedFilters() {
            fetch('/list_filters')
            .then(response => response.json())
            .then(data => {
                const listDiv = document.getElementById('savedFiltersList');
                
                if (!data.filters || data.filters.length === 0) {
                    listDiv.innerHTML = '<p style="color: #999; text-align: center;">No saved filters yet</p>';
                } else {
                    listDiv.innerHTML = data.filters.map(f => `
                        <div class="saved-filter-item" data-id="${f.id}">
                            <div class="saved-filter-name">${f.name}</div>
                            <div class="saved-filter-desc">${f.description || 'No description'}</div>
                        </div>
                    `).join('');
                }
            })
            .catch(error => {
                console.error('Error loading filters:', error);
            });
        }
        
        function saveFilter() {
            const modal = document.getElementById('saveModal');
            modal.style.display = 'flex';
        }
        
        function closeSaveModal() {
            const modal = document.getElementById('saveModal');
            modal.style.display = 'none';
        }
        
        function confirmSave() {
            const name = document.getElementById('filterName').value;
            const description = document.getElementById('filterDescription').value;
            
            if (!name) {
                alert('Please enter a filter name');
                return;
            }
            
            const config = getFilterConfig();
            const filterData = {
                name: name,
                description: description,
                config: config
            };
            
            fetch('/save_filter', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(filterData)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('Filter saved successfully!');
                    closeSaveModal();
                    loadSavedFilters();
                    
                    // Clear inputs
                    document.getElementById('filterName').value = '';
                    document.getElementById('filterDescription').value = '';
                } else {
                    alert('Error saving filter: ' + (data.error || 'Unknown error'));
                }
            })
            .catch(error => {
                alert('Error saving filter: ' + error);
            });
        }
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/test_gmail', methods=['POST'])
def test_gmail():
    """Test filter with Gmail using time range"""
    config = request.json
    print(f"Testing with Gmail - Time Range: {config.get('time_range', 'last_24h')}")
    print(f"Filter config: {json.dumps(config, indent=2)}")
    
    start_time = datetime.now()
    results = fetch_gmail_emails(config)
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # Better estimate of emails checked
    days = get_time_range_days(config.get('time_range', 'last_24h'))
    if days <= 1:
        emails_estimate = 50
    elif days <= 7:
        emails_estimate = 100
    else:
        emails_estimate = 200
    
    return jsonify({
        'results': results,
        'emails_checked': emails_estimate,
        'search_time': elapsed
    })

@app.route('/test_database', methods=['POST'])
def test_database():
    """Test filter with database using time range"""
    config = request.json
    results = []
    
    try:
        # Calculate date filter based on time range
        days = get_time_range_days(config.get('time_range', 'last_24h'))
        date_filter = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        
        conn = sqlite3.connect('goldman_complete.db')
        cursor = conn.cursor()
        
        # Build SQL query with date filter
        conditions = [f"email_date >= '{date_filter}'"]
        params = []
        
        # Add other filter conditions...
        # (Similar to previous implementation)
        
        query = "SELECT subject, sender_name, sender_email, email_date FROM goldman_emails"
        query += " WHERE " + " AND ".join(conditions) if conditions else ""
        query += " ORDER BY email_date DESC LIMIT 20"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        for row in rows:
            results.append({
                'subject': row[0][:60] if row[0] else '',
                'sender': f"{row[1]} <{row[2]}>",
                'date': row[3],
                'matches': ['Database'],
                'source': 'Database'
            })
        
        conn.close()
        
    except Exception as e:
        print(f"Database error: {e}")
    
    return jsonify({
        'results': results,
        'emails_checked': len(results)
    })

@app.route('/save_filter', methods=['POST'])
def save_filter():
    """Save filter configuration to JSON file"""
    data = request.json
    
    try:
        filters_file = 'saved_email_filters.json'
        
        # Load existing filters
        if os.path.exists(filters_file):
            with open(filters_file, 'r') as f:
                filters = json.load(f)
        else:
            filters = []
        
        # Add new filter with ID
        filter_data = {
            'id': len(filters) + 1,
            'name': data['name'],
            'description': data.get('description', ''),
            'config': data['config'],
            'created': datetime.now().isoformat()
        }
        
        filters.append(filter_data)
        
        # Save to file
        with open(filters_file, 'w') as f:
            json.dump(filters, f, indent=2)
        
        print(f"Saved filter: {data['name']}")
        return jsonify({'success': True, 'id': filter_data['id']})
        
    except Exception as e:
        print(f"Error saving filter: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/list_filters')
def list_filters():
    """List saved filters from JSON file"""
    try:
        filters_file = 'saved_email_filters.json'
        
        if os.path.exists(filters_file):
            with open(filters_file, 'r') as f:
                filters = json.load(f)
        else:
            filters = []
        
        # Return summary of filters
        summary = []
        for f in filters:
            summary.append({
                'id': f['id'],
                'name': f['name'],
                'description': f.get('description', ''),
                'created': f.get('created', '')
            })
        
        return jsonify({'filters': summary})
        
    except Exception as e:
        print(f"Error loading filters: {e}")
        return jsonify({'filters': [], 'error': str(e)})

if __name__ == '__main__':
    print("Starting Fast Email Filter Builder on port 8559...")
    print("Default time range: Last 24 Hours")
    print("Access at: http://44.225.226.126:8559")
    app.run(host='0.0.0.0', port=8559, debug=False)
