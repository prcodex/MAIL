# 📧 MAIL - Universal Gmail Viewer (Port 8558)

**Beautiful Gmail-style interface for viewing emails from ALL senders**

## 🎯 Overview

A complete email intelligence system with:
- Exact Gmail interface (logo, search, folders)
- Filter labels with auto-assigned colors
- OpenAI ada-002 embeddings for semantic search
- Hourly batch processing
- Full HTML email rendering with embedded images

## 🚀 Quick Start

```bash
# Start Gmail Viewer (Port 8558)
python3 universal_gmail_viewer.py

# Start Filter Builder (Port 8559)
python3 email_filter_fast.py

# Run Batch Update
python3 batch_processor.py
```

## 🌐 Access Points

| Service | Port | URL |
|---------|------|-----|
| Gmail Viewer | 8558 | http://44.225.226.126:8558 |
| Filter Builder | 8559 | http://44.225.226.126:8559 |

## 📁 Structure

```
MAIL/
├── universal_gmail_viewer.py   # Main Gmail interface
├── email_filter_fast.py        # Filter builder UI
├── batch_processor.py          # Hourly email processor
├── goldman_gmail_display.html  # HTML template
├── config/
│   └── saved_email_filters.json
└── databases/
    ├── goldman_complete.db        # Main email storage
    └── gmail_intelligence_enhanced.db
```

## ✨ Features

### Gmail Interface
- 📥 Inbox with unread counts
- ⭐ Starred emails
- 📤 Sent folder
- 📄 Drafts
- 🏷️ Filter labels with colors

### Email Display
- Full HTML rendering
- Embedded images (base64)
- Search functionality
- Click to expand

### Filter System
- 13+ active filters
- Auto-assigned colors
- Priority-based matching
- OpenAI embeddings (1536 dimensions)

## 📊 Current Data

- **Total Emails**: 131+
- **Unique Senders**: 40+
- **Active Filters**: 13
- **Update Frequency**: Hourly

## 🔧 Dependencies

```
flask
lancedb
pandas
openai>=2.8.1
beautifulsoup4
```

## 📝 Senders Covered

- Goldman Sachs
- Bloomberg
- Rosenberg Research
- Itau Politico
- Robin Brooks
- Adam Tooze
- Torsten Slok
- Barron's Daily
- And 30+ more...

---

**Created**: November 24, 2025  
**Last Updated**: November 28, 2025
