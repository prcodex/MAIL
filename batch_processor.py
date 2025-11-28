#!/usr/bin/env python3
"""
Email Intelligence v2 - Complete Batch Processor
Processes emails with filter tagging, OpenAI embeddings, and hourly updates
"""

import os
import sys
import json
import sqlite3
import imaplib
import email
from email.header import decode_header
import email.utils
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import hashlib
import base64
from bs4 import BeautifulSoup
import lancedb
import pyarrow as pa
import numpy as np

# Configuration
BATCH_HOURS_INITIAL = 24  # First run: last 24 hours
BATCH_HOURS_UPDATE = 1    # Subsequent runs: last hour
LANCEDB_PATH = '/home/ubuntu/email_intelligence_v2/lancedb_data'
FILTERS_FILE = '/home/ubuntu/newspaper_project/saved_email_filters.json'
GOLDMAN_DB = '/home/ubuntu/newspaper_project/goldman_complete.db'
GMAIL_ADDRESS = "prjfiles@gmail.com"
GMAIL_PASSWORD = "kwgfutaxitoesvlz"
OPENAI_KEY_FILE = '/home/ubuntu/.openai_api_key'

# Load OpenAI API key
try:
    from openai import OpenAI
    with open(OPENAI_KEY_FILE, 'r') as f:
        api_key = f.read().strip()
    openai_client = OpenAI(api_key=api_key)
    EMBEDDINGS_ENABLED = True
    print("✅ OpenAI API initialized successfully")
except Exception as e:
    print(f"⚠️ Warning: OpenAI not available: {e}")
    EMBEDDINGS_ENABLED = False
    openai_client = None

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

def generate_embedding(text: str) -> List[float]:
    """Generate OpenAI ada-002 embedding for text"""
    if not EMBEDDINGS_ENABLED or not openai_client:
        return [0.0] * 1536
    
    try:
        # Limit text to ~2000 tokens (approximately 8000 chars)
        text = text[:8000]
        
        # Use OpenAI v2.8.1 API (November 2025)
        response = openai_client.embeddings.create(
            model="text-embedding-ada-002",
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"  ⚠️ Embedding error (will use zero vector): {str(e)[:100]}")
        return [0.0] * 1536

def extract_email_data(msg) -> Dict:
    """Extract all relevant data from email message"""
    # Extract headers
    subject = decode_mime_header(msg["Subject"]) or ""
    sender = decode_mime_header(msg["From"]) or ""
    message_id = msg["Message-ID"] or ""
    date_tuple = email.utils.parsedate_tz(msg["Date"])
    
    if date_tuple:
        local_date = datetime.fromtimestamp(email.utils.mktime_tz(date_tuple))
    else:
        local_date = datetime.now()
    
    # Parse sender details
    if '<' in sender and '>' in sender:
        sender_name = sender.split('<')[0].strip()
        sender_email = sender.split('<')[1].replace('>', '').strip()
    else:
        sender_name = sender
        sender_email = sender
    
    # Extract body content
    html_content = ""
    plain_content = ""
    images = []
    
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))
            
            if content_type == "text/plain" and "attachment" not in content_disposition:
                try:
                    plain_content += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                except:
                    pass
            
            elif content_type == "text/html" and "attachment" not in content_disposition:
                try:
                    html_content += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                except:
                    pass
            
            elif content_type.startswith("image/"):
                # Extract embedded images
                try:
                    image_data = part.get_payload(decode=True)
                    if image_data:
                        # Convert to base64
                        image_base64 = base64.b64encode(image_data).decode('utf-8')
                        content_id = part.get("Content-ID", "").strip("<>")
                        
                        images.append({
                            'cid': content_id,
                            'type': content_type,
                            'data': f"data:{content_type};base64,{image_base64}"
                        })
                except:
                    pass
    else:
        # Simple message
        try:
            content = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
            if msg.get_content_type() == "text/html":
                html_content = content
            else:
                plain_content = content
        except:
            pass
    
    # Replace CID references in HTML with base64 data
    if html_content and images:
        for img in images:
            if img['cid']:
                html_content = html_content.replace(f"cid:{img['cid']}", img['data'])
    
    # Extract plain text from HTML if no plain content
    if not plain_content and html_content:
        soup = BeautifulSoup(html_content, 'html.parser')
        plain_content = soup.get_text(separator=' ', strip=True)
    
    return {
        'message_id': message_id,
        'subject': subject,
        'sender_name': sender_name,
        'sender_email': sender_email,
        'date': local_date,
        'html_content': html_content,
        'plain_content': plain_content,
        'images': images,
        'has_images': len(images) > 0,
        'has_tables': '<table' in html_content.lower(),
    }

def apply_filters(email_data: Dict, filters: List) -> List[Dict]:
    """Apply all filters and return matches with priority"""
    matching_filters = []
    
    for filter_item in filters:
        config = filter_item['config']
        
        # Check if filter matches
        matches = True
        
        # Check sender filter
        if config.get('sender', {}).get('enabled'):
            sender_match = False
            sender_lower = f"{email_data['sender_name']} {email_data['sender_email']}".lower()
            
            for group in config['sender'].get('groups', []):
                for condition in group.get('conditions', []):
                    value = condition.get('value', '').lower()
                    if value and value in sender_lower:
                        sender_match = True
                        break
                if sender_match:
                    break
            
            if not sender_match:
                matches = False
        
        # Check subject filter
        if matches and config.get('subject', {}).get('enabled'):
            subject_match = False
            subject_lower = email_data['subject'].lower()
            
            for group in config['subject'].get('groups', []):
                for condition in group.get('conditions', []):
                    value = condition.get('value', '').lower()
                    if value and value in subject_lower:
                        subject_match = True
                        break
                if subject_match:
                    break
            
            if not subject_match:
                matches = False
        
        # Check body filter
        if matches and config.get('body', {}).get('enabled'):
            body_match = False
            body_lower = email_data['plain_content'].lower()[:5000]  # Check first 5000 chars
            
            for group in config['body'].get('groups', []):
                for condition in group.get('conditions', []):
                    value = condition.get('value', '').lower()
                    if value and value in body_lower:
                        body_match = True
                        break
                if body_match:
                    break
            
            if not body_match:
                matches = False
        
        # If matches, add to list
        if matches:
            matching_filters.append({
                'name': filter_item['name'],
                'color': filter_item['color'],
                'priority': filter_item['priority']
            })
    
    # Sort by priority (highest first)
    matching_filters.sort(key=lambda x: x['priority'], reverse=True)
    
    return matching_filters

def load_filters() -> List[Dict]:
    """Load filter configurations with colors and priorities"""
    filters = []
    
    try:
        # Load from saved filters file
        if os.path.exists(FILTERS_FILE):
            with open(FILTERS_FILE, 'r') as f:
                saved_filters = json.load(f)
        
        # Load colors and priorities from LanceDB
        db = lancedb.connect(LANCEDB_PATH)
        if "filters_applied" in db.table_names():
            filters_table = db.open_table("filters_applied")
            filters_df = filters_table.to_pandas()
            
            # Create lookup dictionary
            filter_metadata = {}
            for _, row in filters_df.iterrows():
                filter_metadata[row['filter_name']] = {
                    'color': row['assigned_color'],
                    'priority': row['filter_priority']
                }
            
            # Combine with saved filters
            for filter_item in saved_filters:
                name = filter_item.get('name', '')
                if name in filter_metadata:
                    filters.append({
                        'name': name,
                        'config': filter_item.get('config', {}),
                        'color': filter_metadata[name]['color'],
                        'priority': filter_metadata[name]['priority']
                    })
        
    except Exception as e:
        print(f"Error loading filters: {e}")
    
    return filters

def update_goldman_db(email_record: Dict):
    """Update the existing Goldman database to preserve 8558 functionality"""
    try:
        conn = sqlite3.connect(GOLDMAN_DB)
        cursor = conn.cursor()
        
        # Check if email already exists
        cursor.execute("SELECT id FROM goldman_emails WHERE subject = ? AND sender_email = ? AND date_received = ?",
                      (email_record['subject'], email_record['sender_email'], 
                       email_record['date_received'].strftime('%Y-%m-%d %H:%M:%S')))
        
        if not cursor.fetchone():
            # Insert new email
            cursor.execute('''
                INSERT INTO goldman_emails (
                    subject, sender_name, sender_email, date_sent, date_received,
                    content_html, content_plain, message_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                email_record['subject'],
                email_record['sender_name'],
                email_record['sender_email'],
                email_record['date_received'].strftime('%Y-%m-%d %H:%M:%S'),  # Use same for both
                email_record['date_received'].strftime('%Y-%m-%d %H:%M:%S'),
                email_record['html_content'],
                email_record['plain_content'],
                email_record['message_id']
            ))
            
            conn.commit()
        
        conn.close()
        
    except Exception as e:
        print(f"Error updating Goldman DB: {e}")

def process_email_batch(hours_back: int = 1):
    """Main batch processing function"""
    batch_id = hashlib.md5(str(datetime.now()).encode()).hexdigest()[:8]
    batch_start = datetime.now()
    
    print(f"=" * 60)
    print(f"Batch Processing Started - ID: {batch_id}")
    print(f"Time Range: Last {hours_back} hours")
    print(f"Start Time: {batch_start}")
    print(f"=" * 60)
    
    # Connect to LanceDB
    db = lancedb.connect(LANCEDB_PATH)
    emails_table = db.open_table("emails_master")
    batch_table = db.open_table("batch_runs")
    
    # Create batch run record
    batch_record = {
        'batch_id': batch_id,
        'start_time': batch_start,
        'end_time': batch_start,  # Will update later
        'emails_processed': 0,
        'new_emails': 0,
        'updated_emails': 0,
        'errors': 0,
        'status': 'running'
    }
    
    # Load filters
    print("\nLoading filters...")
    filters = load_filters()
    print(f"  Loaded {len(filters)} filters")
    
    # Connect to Gmail
    print("\nConnecting to Gmail...")
    mail = imaplib.IMAP4_SSL("imap.gmail.com")
    mail.login(GMAIL_ADDRESS, GMAIL_PASSWORD)
    mail.select("inbox")
    
    # Search for emails
    since_date = (datetime.now() - timedelta(hours=hours_back)).strftime("%d-%b-%Y")
    search_query = f'(SINCE {since_date})'
    
    print(f"  Search query: {search_query}")
    status, messages = mail.search(None, search_query)
    
    new_emails = []
    emails_processed = 0
    new_count = 0
    error_count = 0
    
    if status == "OK" and messages[0]:
        email_ids = messages[0].split()
        print(f"  Found {len(email_ids)} emails to check")
        
        # Process in batches (max 100 per run for hourly updates)
        max_emails = min(100, len(email_ids))
        email_ids = sorted(email_ids, reverse=True)[:max_emails]
        
        print(f"\nProcessing {len(email_ids)} emails...")
        
        for idx, num in enumerate(email_ids):
            try:
                # Progress indicator
                if idx % 10 == 0:
                    print(f"  Progress: {idx}/{len(email_ids)}")
                
                # Fetch email
                status, msg_data = mail.fetch(num, "(RFC822)")
                if status != "OK":
                    continue
                
                # Parse email
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                
                # Extract data
                email_data = extract_email_data(msg)
                emails_processed += 1
                
                # Generate unique ID
                email_id = hashlib.md5(email_data['message_id'].encode()).hexdigest()
                
                # Check if already processed
                existing = emails_table.search().where(f"id = '{email_id}'").limit(1).to_pandas()
                if not existing.empty:
                    continue  # Skip if already exists
                
                # Apply filters
                matching_filters = apply_filters(email_data, filters)
                
                # Only process emails that match at least one filter
                if not matching_filters:
                    continue
                
                # Generate embedding for semantic search
                print(f"    Processing: {email_data['subject'][:50]}")
                search_text = f"{email_data['subject']} {email_data['sender_name']} {email_data['plain_content'][:1000]}"
                embedding = generate_embedding(search_text)
                
                # Prepare for LanceDB
                email_record = {
                    'id': email_id,
                    'message_id': email_data['message_id'],
                    'sender_name': email_data['sender_name'],
                    'sender_email': email_data['sender_email'],
                    'subject': email_data['subject'],
                    'date_received': email_data['date'],
                    'html_content': email_data['html_content'],
                    'plain_content': email_data['plain_content'],
                    'embedding': embedding,
                    'filter_tags': [f['name'] for f in matching_filters],
                    'filter_colors': [f['color'] for f in matching_filters],
                    'filter_priority': matching_filters[0]['priority'] if matching_filters else 0,
                    'import_timestamp': datetime.now(),
                    'source': 'gmail',
                    'has_images': email_data['has_images'],
                    'has_tables': email_data['has_tables'],
                    'has_attachments': False,
                    'ai_summary': '',  # Can add AI summary later
                    'ai_themes': '',
                    'ai_score': 0.0
                }
                
                new_emails.append(email_record)
                new_count += 1
                
                # Also update Goldman DB for 8558 compatibility
                update_goldman_db(email_record)
                
                # Insert in batches of 10
                if len(new_emails) >= 10:
                    emails_table.add(new_emails)
                    print(f"    Inserted batch of {len(new_emails)} emails")
                    new_emails = []
                
            except Exception as e:
                print(f"    Error processing email: {e}")
                error_count += 1
                continue
        
        # Insert remaining emails
        if new_emails:
            emails_table.add(new_emails)
            print(f"    Inserted final batch of {len(new_emails)} emails")
    
    mail.logout()
    
    # Update batch record
    batch_record.update({
        'end_time': datetime.now(),
        'emails_processed': emails_processed,
        'new_emails': new_count,
        'updated_emails': 0,
        'errors': error_count,
        'status': 'completed'
    })
    
    batch_table.add([batch_record])
    
    print(f"\n" + "=" * 60)
    print(f"Batch Processing Complete")
    print(f"  Emails Processed: {emails_processed}")
    print(f"  New Emails Added: {new_count}")
    print(f"  Errors: {error_count}")
    print(f"  Duration: {(datetime.now() - batch_start).total_seconds():.1f} seconds")
    print(f"=" * 60)
    
    return new_count

def main():
    """Main entry point"""
    # Determine batch hours based on whether this is first run
    db = lancedb.connect(LANCEDB_PATH)
    
    if "emails_master" in db.table_names():
        table = db.open_table("emails_master")
        df = table.to_pandas()
        
        if len(df) == 0:
            # First run - process last 24 hours
            print("First run detected - processing last 24 hours")
            batch_hours = BATCH_HOURS_INITIAL
        else:
            # Subsequent run - process last hour
            print("Update run - processing last hour")
            batch_hours = BATCH_HOURS_UPDATE
    else:
        print("Database not initialized! Run setup first.")
        sys.exit(1)
    
    # Process emails
    new_emails = process_email_batch(batch_hours)
    
    # Return success code
    sys.exit(0 if new_emails >= 0 else 1)

if __name__ == "__main__":
    main()
