#!/usr/bin/env python3
"""
Universal Gmail Viewer - Beautiful Gmail Interface for ALL Senders
Works with both Goldman DB and LanceDB emails
Port 8558
"""

import sqlite3
import json
import os
from datetime import datetime
from flask import Flask, render_template_string, jsonify, request, send_file
import base64
from io import BytesIO

app = Flask(__name__)

# Configuration
GOLDMAN_DB = '/home/ubuntu/newspaper_project/goldman_complete.db'
GMAIL_DB = '/home/ubuntu/newspaper_project/gmail_intelligence_enhanced.db'
LANCEDB_PATH = '/home/ubuntu/email_intelligence_v2/lancedb_data'

# Beautiful Gmail HTML Template
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Gmail</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Google Sans', Roboto, RobotoDraft, Helvetica, Arial, sans-serif;
            background: #fff;
            color: #202124;
            font-size: 14px;
        }
        
        /* Gmail Header */
        .gmail-header {
            display: flex;
            align-items: center;
            padding: 8px 24px;
            border-bottom: 1px solid #eceff1;
            height: 64px;
            background: #fff;
        }
        
        .gmail-logo {
            display: flex;
            align-items: center;
            margin-right: 20px;
        }
        
        .gmail-logo img {
            height: 40px;
        }
        
        .gmail-logo-text {
            font-size: 22px;
            color: #5f6368;
            margin-left: 4px;
            font-weight: 400;
        }
        
        .search-bar {
            flex: 1;
            max-width: 720px;
            margin: 0 auto;
        }
        
        .search-container {
            display: flex;
            align-items: center;
            background: #f1f3f4;
            border-radius: 8px;
            padding: 0 8px;
            height: 46px;
            transition: background 100ms ease-in, width 100ms ease-out;
        }
        
        .search-container:focus-within {
            background: #fff;
            box-shadow: 0 1px 1px 0 rgba(65,69,73,0.3), 0 1px 3px 1px rgba(65,69,73,0.15);
        }
        
        .search-icon {
            padding: 0 8px;
            color: #5f6368;
        }
        
        .search-input {
            flex: 1;
            border: none;
            background: none;
            outline: none;
            font-size: 16px;
            color: #202124;
        }
        
        /* Main Layout */
        .gmail-container {
            display: flex;
            height: calc(100vh - 64px);
        }
        
        /* Sidebar */
        .gmail-sidebar {
            width: 256px;
            padding: 0 8px;
            background: #fff;
            overflow-y: auto;
        }
        
        .compose-btn {
            margin: 16px 0 16px 8px;
            padding: 0 24px 0 0;
            height: 56px;
            min-width: 96px;
            border-radius: 16px;
            font-size: 14px;
            font-weight: 500;
            background: #c2e7ff;
            color: #001d35;
            border: none;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 12px;
            transition: box-shadow 0.08s linear;
        }
        
        .compose-btn:hover {
            box-shadow: 0 1px 3px 0 rgba(60,64,67,0.3), 0 4px 8px 3px rgba(60,64,67,0.15);
        }
        
        .compose-icon {
            margin-left: 16px;
            font-size: 24px;
        }
        
        .nav-item {
            display: flex;
            align-items: center;
            padding: 0 12px 0 26px;
            height: 32px;
            border-radius: 0 16px 16px 0;
            cursor: pointer;
            color: #202124;
            font-size: 14px;
            font-weight: 400;
            transition: background 0.1s;
        }
        
        .nav-item:hover {
            background: #f1f3f4;
        }
        
        .nav-item.active {
            background: #fce8e6;
            color: #d33b27;
            font-weight: 500;
        }
        
        .nav-icon {
            margin-right: 18px;
            font-size: 20px;
            width: 20px;
            text-align: center;
        }
        
        .nav-count {
            margin-left: auto;
            font-size: 14px;
            font-weight: 500;
        }
        
        /* Email List */
        .gmail-main {
            flex: 1;
            display: flex;
            flex-direction: column;
            background: #fff;
            border-left: 1px solid #e0e0e0;
        }
        
        .toolbar {
            display: flex;
            align-items: center;
            padding: 0 16px;
            height: 48px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        .toolbar-btn {
            padding: 8px;
            margin: 0 2px;
            background: none;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            color: #5f6368;
        }
        
        .toolbar-btn:hover {
            background: #f1f3f4;
        }
        
        /* Email List Items */
        .email-list {
            flex: 1;
            overflow-y: auto;
        }
        
        .email-item {
            display: flex;
            align-items: center;
            padding: 0 16px;
            height: 40px;
            border-bottom: 1px solid #f1f3f4;
            cursor: pointer;
            transition: background 0.1s;
            position: relative;
        }
        
        .email-item:hover {
            box-shadow: inset 1px 0 0 #dadce0, inset -1px 0 0 #dadce0, 0 1px 2px 0 rgba(60,64,67,0.3), 0 1px 3px 1px rgba(60,64,67,0.15);
            z-index: 1;
        }
        
        .email-item.unread {
            background: #fff;
            font-weight: 600;
        }
        
        .email-checkbox {
            margin-right: 12px;
        }
        
        .email-star {
            margin-right: 12px;
            color: #dadce0;
            cursor: pointer;
            font-size: 20px;
        }
        
        .email-star.starred {
            color: #fbbc04;
        }
        
        .email-sender {
            min-width: 200px;
            max-width: 200px;
            margin-right: 16px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            color: #202124;
        }
        
        .email-content {
            flex: 1;
            display: flex;
            overflow: hidden;
            margin-right: 16px;
        }
        
        .email-subject {
            color: #202124;
            margin-right: 8px;
            white-space: nowrap;
        }
        
        .email-snippet {
            color: #5f6368;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            font-weight: 400;
        }
        
        .email-date {
            color: #202124;
            font-size: 14px;
            white-space: nowrap;
        }
        
        /* Filter Tags */
        .filter-tags {
            display: inline-flex;
            gap: 4px;
            margin-left: 8px;
        }
        
        .filter-tag {
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 11px;
            font-weight: 500;
            color: white;
            white-space: nowrap;
        }
        
        /* Email Detail View */
        .email-detail {
            position: fixed;
            top: 64px;
            right: 0;
            bottom: 0;
            width: 70%;
            background: white;
            border-left: 1px solid #e0e0e0;
            z-index: 100;
            display: none;
            flex-direction: column;
            animation: slideIn 0.2s ease-out;
        }
        
        .email-detail.active {
            display: flex;
        }
        
        @keyframes slideIn {
            from {
                transform: translateX(100%);
            }
            to {
                transform: translateX(0);
            }
        }
        
        .email-header {
            padding: 20px 24px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        .email-subject-detail {
            font-size: 22px;
            color: #202124;
            margin-bottom: 16px;
            font-weight: 400;
        }
        
        .email-meta {
            display: flex;
            align-items: center;
            gap: 16px;
            font-size: 14px;
        }
        
        .email-sender-detail {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .sender-avatar {
            width: 40px;
            height: 40px;
            border-radius: 50%;
            background: #ea4335;
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 500;
            font-size: 16px;
        }
        
        .sender-info {
            display: flex;
            flex-direction: column;
        }
        
        .sender-name {
            font-weight: 500;
            color: #202124;
        }
        
        .sender-email {
            color: #5f6368;
            font-size: 12px;
        }
        
        .email-body {
            flex: 1;
            padding: 24px;
            overflow-y: auto;
        }
        
        .email-content-html {
            font-size: 14px;
            line-height: 1.5;
            color: #202124;
        }
        
        .email-content-html img {
            max-width: 100%;
            height: auto;
        }
        
        .close-detail {
            position: absolute;
            top: 20px;
            right: 20px;
            background: none;
            border: none;
            font-size: 24px;
            color: #5f6368;
            cursor: pointer;
            padding: 8px;
            border-radius: 4px;
        }
        
        .close-detail:hover {
            background: #f1f3f4;
        }
        
        /* Empty state */
        .empty-state {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: #5f6368;
        }
        
        .empty-icon {
            font-size: 64px;
            margin-bottom: 16px;
        }
        
        /* Loading */
        .loading {
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: #5f6368;
        }
    </style>
</head>
<body>
    <!-- Gmail Header -->
    <div class="gmail-header">
        <div class="gmail-logo">
            <svg height="40" viewBox="0 0 40 40" width="40">
                <path fill="#4285f4" d="M6 12v16h8V12L10 8z"/>
                <path fill="#34a853" d="M26 12v16h8V12l-4-4z"/>
                <path fill="#fbbc04" d="M14 12v16h12V12l-6-4z"/>
                <path fill="#ea4335" d="M6 12l4-4 10 7 10-7 4 4v-2c0-1.1-.9-2-2-2H8c-1.1 0-2 .9-2 2v2z"/>
            </svg>
            <span class="gmail-logo-text">Gmail</span>
        </div>
        
        <div class="search-bar">
            <div class="search-container">
                <span class="search-icon">🔍</span>
                <input type="text" class="search-input" placeholder="Search mail" id="searchInput">
            </div>
        </div>
        
        <div style="margin-left: auto; padding-right: 16px;">
            <button class="toolbar-btn">⚙️</button>
            <button class="toolbar-btn">📊</button>
        </div>
    </div>
    
    <!-- Main Container -->
    <div class="gmail-container">
        <!-- Sidebar -->
        <div class="gmail-sidebar">
            <button class="compose-btn">
                <span class="compose-icon">✏️</span>
                <span>Compose</span>
            </button>
            
            <div class="nav-item active">
                <span class="nav-icon">📥</span>
                <span>Inbox</span>
                <span class="nav-count" id="inboxCount">0</span>
            </div>
            <div class="nav-item">
                <span class="nav-icon">⭐</span>
                <span>Starred</span>
            </div>
            <div class="nav-item">
                <span class="nav-icon">📤</span>
                <span>Sent</span>
            </div>
            <div class="nav-item">
                <span class="nav-icon">📄</span>
                <span>Drafts</span>
            </div>
            
            <hr style="margin: 16px 0; border: none; border-top: 1px solid #e0e0e0;">
            
            <div style="padding: 8px 26px; font-size: 12px; color: #5f6368; font-weight: 500;">
                LABELS
            </div>
            
            <div id="filterLabels"></div>
        </div>
        
        <!-- Main Email Area -->
        <div class="gmail-main">
            <!-- Toolbar -->
            <div class="toolbar">
                <input type="checkbox" class="toolbar-btn">
                <button class="toolbar-btn" onclick="refreshEmails()">🔄</button>
                <button class="toolbar-btn">⋮</button>
                
                <div style="margin-left: auto; display: flex; align-items: center; gap: 16px;">
                    <span style="color: #5f6368; font-size: 14px;">
                        <span id="emailRange">1-50</span> of <span id="totalEmails">0</span>
                    </span>
                    <button class="toolbar-btn">‹</button>
                    <button class="toolbar-btn">›</button>
                </div>
            </div>
            
            <!-- Email List -->
            <div class="email-list" id="emailList">
                <div class="loading">Loading emails...</div>
            </div>
        </div>
    </div>
    
    <!-- Email Detail Panel -->
    <div class="email-detail" id="emailDetail">
        <button class="close-detail" onclick="closeDetail()">×</button>
        <div class="email-header">
            <div class="email-subject-detail" id="detailSubject"></div>
            <div class="email-meta">
                <div class="email-sender-detail">
                    <div class="sender-avatar" id="senderAvatar">G</div>
                    <div class="sender-info">
                        <div class="sender-name" id="detailSenderName"></div>
                        <div class="sender-email" id="detailSenderEmail"></div>
                    </div>
                </div>
                <div style="margin-left: auto; color: #5f6368;">
                    <span id="detailDate"></span>
                </div>
            </div>
            <div class="filter-tags" id="detailTags"></div>
        </div>
        <div class="email-body">
            <div class="email-content-html" id="detailContent"></div>
        </div>
    </div>
    
    <script>
        let allEmails = [];
        let currentEmail = null;
        
        // Load emails on startup
        document.addEventListener('DOMContentLoaded', function() {
            loadEmails();
            loadFilters();
            
            // Search functionality
            document.getElementById('searchInput').addEventListener('keyup', function(e) {
                if (e.key === 'Enter') {
                    searchEmails(this.value);
                }
            });
        });
        
        function loadEmails() {
            fetch('/api/emails')
                .then(response => response.json())
                .then(data => {
                    allEmails = data.emails;
                    displayEmails(allEmails);
                    document.getElementById('inboxCount').textContent = allEmails.length;
                    document.getElementById('totalEmails').textContent = allEmails.length;
                    document.getElementById('emailRange').textContent = `1-${Math.min(50, allEmails.length)}`;
                })
                .catch(error => console.error('Error loading emails:', error));
        }
        
        function loadFilters() {
            fetch('/api/filters')
                .then(response => response.json())
                .then(data => {
                    const filterLabels = document.getElementById('filterLabels');
                    filterLabels.innerHTML = data.filters.map(filter => `
                        <div class="nav-item" onclick="filterByTag('${filter.name}')">
                            <span class="nav-icon" style="color: ${filter.color};">●</span>
                            <span>${filter.name}</span>
                            <span class="nav-count">${filter.count || ''}</span>
                        </div>
                    `).join('');
                });
        }
        
        function displayEmails(emails) {
            const emailList = document.getElementById('emailList');
            
            if (emails.length === 0) {
                emailList.innerHTML = '<div class="empty-state"><span class="empty-icon">📭</span>No emails</div>';
                return;
            }
            
            emailList.innerHTML = emails.slice(0, 50).map(email => {
                const initial = (email.sender_name || 'U')[0].toUpperCase();
                const tags = (email.filter_tags || []).map((tag, idx) => 
                    `<span class="filter-tag" style="background: ${email.filter_colors ? email.filter_colors[idx] : '#999'};">${tag}</span>`
                ).join('');
                
                return `
                    <div class="email-item ${email.unread ? 'unread' : ''}" onclick="showDetail('${email.id}')">
                        <input type="checkbox" class="email-checkbox" onclick="event.stopPropagation()">
                        <span class="email-star" onclick="event.stopPropagation(); toggleStar(this)">☆</span>
                        <div class="email-sender">${email.sender_name || email.sender_email}</div>
                        <div class="email-content">
                            <span class="email-subject">${email.subject || '(no subject)'}</span>
                            <span class="filter-tags">${tags}</span>
                            <span class="email-snippet"> - ${email.snippet || ''}</span>
                        </div>
                        <div class="email-date">${formatDate(email.date)}</div>
                    </div>
                `;
            }).join('');
        }
        
        function showDetail(emailId) {
            const email = allEmails.find(e => e.id == emailId);
            if (!email) return;
            
            currentEmail = email;
            
            // Set content
            document.getElementById('detailSubject').textContent = email.subject || '(no subject)';
            document.getElementById('detailSenderName').textContent = email.sender_name || 'Unknown';
            document.getElementById('detailSenderEmail').textContent = email.sender_email || '';
            document.getElementById('senderAvatar').textContent = (email.sender_name || 'U')[0].toUpperCase();
            document.getElementById('detailDate').textContent = formatFullDate(email.date);
            
            // Add filter tags
            const tags = (email.filter_tags || []).map((tag, idx) => 
                `<span class="filter-tag" style="background: ${email.filter_colors ? email.filter_colors[idx] : '#999'};">${tag}</span>`
            ).join('');
            document.getElementById('detailTags').innerHTML = tags;
            
            // Display HTML content or plain text
            const content = email.html_content || email.plain_content || 'No content';
            document.getElementById('detailContent').innerHTML = content;
            
            // Show detail panel
            document.getElementById('emailDetail').classList.add('active');
        }
        
        function closeDetail() {
            document.getElementById('emailDetail').classList.remove('active');
        }
        
        function toggleStar(element) {
            element.textContent = element.textContent === '☆' ? '★' : '☆';
            element.classList.toggle('starred');
        }
        
        function searchEmails(query) {
            if (!query) {
                displayEmails(allEmails);
                return;
            }
            
            const filtered = allEmails.filter(email => 
                email.subject?.toLowerCase().includes(query.toLowerCase()) ||
                email.sender_name?.toLowerCase().includes(query.toLowerCase()) ||
                email.sender_email?.toLowerCase().includes(query.toLowerCase()) ||
                email.plain_content?.toLowerCase().includes(query.toLowerCase())
            );
            
            displayEmails(filtered);
        }
        
        function filterByTag(tag) {
            const filtered = allEmails.filter(email => 
                email.filter_tags && email.filter_tags.includes(tag)
            );
            displayEmails(filtered);
        }
        
        function refreshEmails() {
            loadEmails();
        }
        
        function formatDate(dateStr) {
            if (!dateStr) return '';
            const date = new Date(dateStr);
            const now = new Date();
            const diff = now - date;
            
            if (diff < 86400000) {
                return date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
            } else if (diff < 172800000) {
                return 'Yesterday';
            } else if (diff < 604800000) {
                return date.toLocaleDateString('en-US', { weekday: 'short' });
            } else {
                return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
            }
        }
        
        function formatFullDate(dateStr) {
            if (!dateStr) return '';
            const date = new Date(dateStr);
            return date.toLocaleDateString('en-US', { 
                weekday: 'short', 
                year: 'numeric', 
                month: 'short', 
                day: 'numeric',
                hour: 'numeric',
                minute: '2-digit'
            });
        }
        
        // Keyboard shortcuts
        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                closeDetail();
            }
        });
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/emails')
def get_all_emails():
    """Get emails from ALL sources"""
    all_emails = []
    
    try:
        # 1. Get emails from Goldman database
        conn = sqlite3.connect(GOLDMAN_DB)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, subject, sender_name, sender_email, date_received, 
                   content_html, content_plain, message_id
            FROM goldman_emails 
            ORDER BY date_received DESC 
            LIMIT 200
        ''')
        
        goldman_emails = cursor.fetchall()
        conn.close()
        
        # 2. Get emails from main Gmail database
        try:
            conn2 = sqlite3.connect(GMAIL_DB)
            cursor2 = conn2.cursor()
            
            cursor2.execute('''
                SELECT id, subject, sender_name, sender_email, date_received, 
                       email_content, email_content, message_id
                FROM emails 
                ORDER BY date_received DESC 
                LIMIT 200
            ''')
            
            gmail_emails = cursor2.fetchall()
            conn2.close()
        except:
            gmail_emails = []
        
        # 3. Get filter tags from LanceDB
        filter_tags = {}
        try:
            import lancedb
            db = lancedb.connect(LANCEDB_PATH)
            if "emails_master" in db.table_names():
                table = db.open_table("emails_master")
                tags_df = table.to_pandas()
                
                for _, row in tags_df.iterrows():
                    # Create a unique key for matching
                    email_key = row['subject'][:50] if row['subject'] else row['message_id']
                    filter_tags[email_key] = {
                        'tags': row['filter_tags'] if row['filter_tags'] else [],
                        'colors': row['filter_colors'] if row['filter_colors'] else []
                    }
        except:
            pass
        
        # Combine all emails
        seen_ids = set()
        
        # Process Goldman emails
        for row in goldman_emails:
            email_id = f"goldman_{row[0]}"
            if email_id not in seen_ids:
                seen_ids.add(email_id)
                
                # Get filter tags if available
                email_key = row[1][:50] if row[1] else row[7]
                tags_info = filter_tags.get(email_key, {'tags': [], 'colors': []})
                
                # Convert to list if numpy array
                tags = tags_info['tags']
                colors = tags_info['colors']
                if hasattr(tags, 'tolist'):
                    tags = tags.tolist() if tags is not None else []
                if hasattr(colors, 'tolist'):
                    colors = colors.tolist() if colors is not None else []
                
                # Extract snippet from plain content
                snippet = ''
                if row[6]:  # content_plain
                    snippet = row[6][:100].replace('\n', ' ')
                
                all_emails.append({
                    'id': email_id,
                    'subject': row[1],
                    'sender_name': row[2],
                    'sender_email': row[3],
                    'date': row[4],
                    'html_content': row[5],
                    'plain_content': row[6],
                    'snippet': snippet,
                    'filter_tags': tags if isinstance(tags, list) else [],
                    'filter_colors': colors if isinstance(colors, list) else [],
                    'source': 'Goldman'
                })
        
        # Process Gmail emails
        for row in gmail_emails:
            email_id = f"gmail_{row[0]}"
            if email_id not in seen_ids:
                seen_ids.add(email_id)
                
                # Get filter tags if available
                email_key = row[1][:50] if row[1] else row[7]
                tags_info = filter_tags.get(email_key, {'tags': [], 'colors': []})
                
                # Convert to list if numpy array
                tags = tags_info['tags']
                colors = tags_info['colors']
                if hasattr(tags, 'tolist'):
                    tags = tags.tolist() if tags is not None else []
                if hasattr(colors, 'tolist'):
                    colors = colors.tolist() if colors is not None else []
                
                # Extract snippet
                snippet = ''
                if row[5]:  # email_content
                    snippet = row[5][:100].replace('\n', ' ')
                
                all_emails.append({
                    'id': email_id,
                    'subject': row[1],
                    'sender_name': row[2],
                    'sender_email': row[3],
                    'date': row[4],
                    'html_content': row[5],
                    'plain_content': row[6],
                    'snippet': snippet,
                    'filter_tags': tags if isinstance(tags, list) else [],
                    'filter_colors': colors if isinstance(colors, list) else [],
                    'source': 'Gmail'
                })
        
        # Sort by date
        all_emails.sort(key=lambda x: x['date'] if x['date'] else '', reverse=True)
        
    except Exception as e:
        print(f"Error loading emails: {e}")
        import traceback
        traceback.print_exc()
    
    return jsonify({'emails': all_emails[:200]})  # Limit to 200 most recent

@app.route('/api/filters')
def get_filters():
    """Get all filter labels with colors"""
    filters = []
    
    try:
        import lancedb
        db = lancedb.connect(LANCEDB_PATH)
        
        if "filters_applied" in db.table_names():
            filters_table = db.open_table("filters_applied")
            filters_df = filters_table.to_pandas()
            
            for _, row in filters_df.iterrows():
                filters.append({
                    'name': row['filter_name'],
                    'color': row['assigned_color'],
                    'count': row.get('emails_matched', 0)
                })
    except:
        # Default filters if LanceDB not available
        filters = [
            {'name': 'Goldman Sachs', 'color': '#4285f4', 'count': 20},
            {'name': 'Important', 'color': '#ea4335', 'count': 5},
            {'name': 'Finance', 'color': '#34a853', 'count': 15}
        ]
    
    return jsonify({'filters': filters})

@app.route('/api/email/<email_id>')
def get_email_detail(email_id):
    """Get full email details"""
    # Implementation for getting single email with all details
    return jsonify({'email': {}})

if __name__ == '__main__':
    print("Universal Gmail Viewer starting on port 8558...")
    print("Beautiful Gmail interface for ALL senders")
    app.run(host='0.0.0.0', port=8558, debug=False)
