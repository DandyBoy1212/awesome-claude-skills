---
name: ghl-conversations
description: Manage Scoop Patrol's GoHighLevel conversations — read unread messages, send SMS/Email/WhatsApp to customers, run group campaigns with tag-based reply tracking that persists across sessions and agents, and search message history. Use whenever the user asks about messages, inbox, replies, or wants to contact customers. Also use for bulk/group messaging with follow-up tracking. Triggers include "message", "text", "send", "reply", "email", "unread", "inbox", "outstanding", "who replied", "how many replied", "bulk message", "group text", "campaign", "send them", "tell them", "message all", "check replies", any reference to messaging customers or reading conversations in GHL/GoHighLevel. Works alongside ghl-ops and ghl-crm-search — this skill handles the MESSAGING layer while those handle contact data and CRM updates.
---

# ghl-conversations

Manage Scoop Patrol's GoHighLevel conversations — read messages, send SMS/Email/WhatsApp, run group campaigns with tag-based tracking that persists across sessions and agents.

## When to Use

- User asks about unread messages, outstanding replies, or inbox status
- User wants to read conversation history for a customer
- User wants to send a message (SMS, Email, WhatsApp) to a customer
- User wants to send a group/bulk message to a set of customers
- User asks "how many replied?" to a previous group message
- User wants to search message content for something only in conversations (not contact fields)
- User says: "message", "text", "email", "send", "reply", "unread", "inbox", "campaign", "who replied", "bulk message", "group text"

## Architecture: Tag-Based Campaign Tracking

When sending to a group, every recipient gets a GHL tag like `msg:fife-route-split:20260427`. This means:

1. **Any agent can pick up the thread** — Claude, VAPI, N8N. Just query the tag.
2. **Persists across sessions** — tags live in GHL, not local files.
3. **The agent MUST tell the user the tag** so they can reference it later.

Tag convention: `msg:{slug}:{YYYYMMDD}` — lowercase, hyphenated, date-stamped.

## Setup

Requires these env vars (from `.env` or `/mnt/project/_env`):

```
GHL_API_KEY=pit-xxxxx
GHL_LOCATION_ID=xxxxx
```

The GHL token needs these scopes:
- `conversations.readonly` — search/list conversations
- `conversations/message.readonly` — read messages
- `conversations/message.write` — send messages

If `conversations.readonly` is missing, the skill falls back to the contacts API + a schedule-cancel trick for conversation lookups.

## Functions

```python
import sys
sys.path.insert(0, '/mnt/skills/user/ghl-conversations/scripts')
from ghl_conversations import *
```

### Read Operations

```python
# Get unread/outstanding messages
unreads = get_unread(limit=50)
# Returns: [{contact_id, conversation_id, name, phone, email, last_message, unread_count}]

# Get conversation history for a contact
messages = get_history(contact_id, limit=50, message_type=None)
# Returns: [{message_id, direction, body, type, status, date, attachments}]
# message_type: "TYPE_SMS", "TYPE_EMAIL", etc. (optional filter)
```

### Send Operations

```python
# Send SMS (default)
send_message(contact_id, "Your service is confirmed for Tuesday!", "SMS")

# Send Email (html auto-generated from message if not provided)
send_message(contact_id, "Details attached.", "Email",
             subject="Service Update", html="<p>Details attached.</p>")

# Send WhatsApp
send_message(contact_id, "Quick update...", "WhatsApp")
```

### Campaign Operations (Group Messaging)

```python
# 1. Send to a group — tags all recipients automatically
campaign = send_campaign(
    contacts,           # List of {id, name} dicts (from ghl-ops search_index)
    "Hi! We're splitting Fife routes across Tue/Wed. Reply with your preference.",
    label="Fife route split",   # -> tag: msg:fife-route-split:20260428
    msg_type="SMS",
)
# TELL THE USER: "Tagged as msg:fife-route-split:20260428"

# 2. Check replies later (any session, any agent)
status = get_campaign_replies("msg:fife-route-split:20260428")
# Returns: {total, replied, no_reply, replied_list, no_reply_list}
# replied_list: [{name, contact_id, reply, reply_date}]
# no_reply_list: [{name, contact_id, phone, email}]

# 3. Reply to individuals from the results
send_message(status["replied_list"][0]["contact_id"], "Great, you're on Wednesday!", "SMS")

# 4. Clean up tags when campaign is resolved
remove_campaign_tag("msg:fife-route-split:20260428")

# 5. List recent campaigns
campaigns = list_campaigns(days_back=30)
```

### Search Operations

```python
# ALWAYS use ghl-ops search_index FIRST for contact field data
# (dog breeds, postcodes, names, service days, etc.)
# Only use this for content that lives exclusively in messages:

matches = search_message_bodies("broken gate", days_back=30)
# Returns: [{contact_id, name, message_snippet, message_date}]
# WARNING: Brute-force scan — slow for large contact lists
```

### Utility

```python
# Mark conversation as read
mark_read(conversation_id)

# Tag helpers
make_campaign_tag("Fife route split")  # -> "msg:fife-route-split:20260428"
```

## Integration with Other Skills

The three GHL skills chain together:

1. **ghl-crm-search** — Find contacts by name, postcode, dog, tag, etc.
2. **ghl-conversations** — Read history, send messages, run campaigns
3. **ghl-ops** — Update contact fields, service days, tags, frequencies

**Example workflow:**
```
User: "Send all DD5 customers a text about the new twice-weekly service"
Agent:
  1. ghl-ops search_index(["dd5"]) → list of DD5 contacts
  2. ghl-conversations send_campaign(contacts, msg, label="dd5 twice weekly")
  3. Tell user: "Sent to 12 contacts. Tagged as msg:dd5-twice-weekly:20260428"

User (later, maybe different agent): "How many DD5 folk replied about twice weekly?"
Agent:
  1. ghl-conversations get_campaign_replies("msg:dd5-twice-weekly:20260428")
  2. "8 replied, 4 haven't. Mrs Smith said yes, John asked about pricing..."

User: "Tell John it's £45/month and tell Mrs Smith we'll start next week"
Agent:
  1. ghl-conversations send_message(john_id, "...", "SMS")
  2. ghl-conversations send_message(mrs_smith_id, "...", "SMS")
```

## Important Notes

- **Message sign-off**: First/formal messages to customers should be signed off with "Team Scoop Patrol 🐾". Casual follow-ups in an ongoing thread don't need it, but any initial outreach, service updates, or campaign messages should end with it.
- **Email requires html**: GHL rejects emails without an html body. The skill auto-generates `<p>message</p>` if html isn't provided.
- **DND contacts**: Sending to contacts with DND enabled will fail gracefully — the tag is still applied so they show in campaign tracking.
- **Message search is slow**: `search_message_bodies()` is brute-force. Use ghl-ops index first. Only fall back to message search for content that exists nowhere else.
- **Tags persist until removed**: Always clean up campaign tags with `remove_campaign_tag()` when a campaign is resolved. Old tags clutter the CRM.
- **Conversation version header**: The conversations API uses `Version: 2021-04-15`. The contacts API uses `Version: 2021-07-28`. The skill handles this automatically.
