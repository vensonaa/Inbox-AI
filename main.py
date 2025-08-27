from fastapi import FastAPI, HTTPException, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, UniqueConstraint
from sqlalchemy.orm import declarative_base
import sqlite3
import asyncio
import os
import json
from datetime import datetime, timedelta
from typing import List, Optional
import httpx
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import groq
import msal
import requests
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Inbox AI", description="AI-powered email and calendar summarization")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database setup
DATABASE_URL = "sqlite:///./inbox_ai.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database models
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, index=True)
    provider = Column(String, index=True)  # 'google' or 'microsoft'
    access_token = Column(Text)
    refresh_token = Column(Text)
    token_expiry = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (UniqueConstraint('email', 'provider', name='_email_provider_uc'),)

class Summary(Base):
    __tablename__ = "summaries"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer)
    time_period = Column(String)
    email_summary = Column(Text)
    calendar_summary = Column(Text)
    email_count = Column(Integer)
    event_count = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

# Create tables
Base.metadata.create_all(bind=engine)

# Templates
templates = Jinja2Templates(directory="templates")

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Google OAuth configuration
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/google/callback")

# Microsoft Graph configuration
MS_CLIENT_ID = os.getenv("MS_CLIENT_ID")
MS_CLIENT_SECRET = os.getenv("MS_CLIENT_SECRET")
MS_REDIRECT_URI = os.getenv("MS_REDIRECT_URI", "http://localhost:8000/auth/microsoft/callback")
MS_AUTHORITY = "https://login.microsoftonline.com/common"

# Groq configuration
groq_client = None
if os.getenv("GROQ_API_KEY"):
    try:
        groq_client = groq.Groq(api_key=os.getenv("GROQ_API_KEY"))
    except Exception as e:
        print(f"Warning: Failed to initialize Groq client: {e}")
        print("Please check your GROQ_API_KEY environment variable")

# Pydantic models
class SummaryRequest(BaseModel):
    time_period: str = "today"

class SummaryResponse(BaseModel):
    email_summary: str
    calendar_summary: str
    email_count: int
    event_count: int
    time_period: str

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Google OAuth flow
def create_flow():
    return Flow.from_client_config(
        {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [GOOGLE_REDIRECT_URI],
            }
        },
        scopes=[
            "https://www.googleapis.com/auth/gmail.readonly",
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/userinfo.email"
        ]
    )

# AI Summarization
async def generate_summary(content: str, content_type: str) -> str:
    if not groq_client:
        return "Summary generation failed: Groq client not initialized. Please check your GROQ_API_KEY environment variable."
    
    try:
        prompt = f"""Summarize the following {content_type} in a concise, actionable format. 
        For emails: Group by sender and highlight key points, deadlines, and action items.
        For calendar: Highlight important meetings, deadlines, and provide a brief overview of the schedule.
        
        Content:
        {content}"""

        response = await groq_client.chat.completions.create(
            model="llama3-8b-8192",  # Fast and cost-effective model
            messages=[
                {"role": "system", "content": "You are a helpful assistant that creates concise, actionable summaries."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=500,
            temperature=0.3,
        )
        
        return response.choices[0].message.content
    except Exception as e:
        print(f"Groq API Error: {e}")
        if "api_key" in str(e).lower():
            return "Summary generation failed: Invalid Groq API key. Please check your configuration."
        elif "quota" in str(e).lower():
            return "Summary generation failed: API quota exceeded. Please check your Groq account."
        else:
            return f"Summary generation failed: {str(e)}"

# Gmail API functions
async def get_emails(credentials: Credentials, time_period: str) -> List[dict]:
    try:
        service = build('gmail', 'v1', credentials=credentials)
        
        # Calculate date range
        now = datetime.utcnow()
        if time_period == "today":
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_period == "week":
            start_date = now - timedelta(days=7)
        elif time_period == "month":
            start_date = now - timedelta(days=30)
        else:
            start_date = now - timedelta(days=1)
        
        # Build query
        query = f"after:{int(start_date.timestamp())}"
        
        # Get messages
        results = service.users().messages().list(
            userId='me', 
            q=query, 
            maxResults=50
        ).execute()
        
        messages = results.get('messages', [])
        emails = []
        
        for message in messages:
            msg = service.users().messages().get(
                userId='me', 
                id=message['id']
            ).execute()
            
            headers = msg['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
            date = next((h['value'] for h in headers if h['name'] == 'Date'), '')
            
            # Extract body
            body = ""
            if 'parts' in msg['payload']:
                for part in msg['payload']['parts']:
                    if part['mimeType'] == 'text/plain':
                        body = part['body']['data']
                        break
            elif 'body' in msg['payload']:
                body = msg['payload']['body']['data']
            
            if body:
                import base64
                body = base64.urlsafe_b64decode(body).decode('utf-8')
            
            emails.append({
                'id': message['id'],
                'subject': subject,
                'from': sender,
                'date': date,
                'body': body[:500]  # Limit body length
            })
        
        return emails
    except Exception as e:
        print(f"Gmail API Error: {e}")
        return []

# Microsoft Graph API functions
def get_ms_access_token(user):
    """Get Microsoft access token using MSAL"""
    try:
        app = msal.ConfidentialClientApplication(
            MS_CLIENT_ID,
            authority=MS_AUTHORITY,
            client_credential=MS_CLIENT_SECRET
        )
        
        # Try to get token from cache
        result = app.acquire_token_silent(
            ["Mail.Read", "Calendars.Read", "User.Read"],
            account=None
        )
        
        if not result:
            # Use refresh token if available
            if user.refresh_token:
                result = app.acquire_token_by_refresh_token(
                    user.refresh_token,
                    ["Mail.Read", "Calendars.Read", "User.Read"]
                )
        
        return result.get('access_token') if result else None
    except Exception as e:
        print(f"MSAL Error: {e}")
        return None

async def get_outlook_emails(user, time_period: str) -> List[dict]:
    """Get emails from Outlook using Microsoft Graph API"""
    try:
        access_token = get_ms_access_token(user)
        if not access_token:
            return []
        
        # Calculate date range
        now = datetime.utcnow()
        if time_period == "today":
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_period == "week":
            start_date = now - timedelta(days=7)
        elif time_period == "month":
            start_date = now - timedelta(days=30)
        else:
            start_date = now - timedelta(days=1)
        
        # Format date for Graph API
        start_date_str = start_date.strftime("%Y-%m-%dT%H:%M:%SZ")
        
        # Build query
        query = f"receivedDateTime ge {start_date_str}"
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        # Get messages
        url = f"https://graph.microsoft.com/v1.0/me/messages?$filter={query}&$top=50&$orderby=receivedDateTime desc"
        response = requests.get(url, headers=headers)
        
        if response.status_code != 200:
            print(f"Graph API Error: {response.status_code} - {response.text}")
            return []
        
        data = response.json()
        messages = data.get('value', [])
        emails = []
        
        for message in messages:
            emails.append({
                'id': message['id'],
                'subject': message.get('subject', 'No Subject'),
                'from': message.get('from', {}).get('emailAddress', {}).get('address', 'Unknown'),
                'date': message.get('receivedDateTime', ''),
                'body': message.get('bodyPreview', '')[:500]  # Limit body length
            })
        
        return emails
    except Exception as e:
        print(f"Outlook API Error: {e}")
        return []

async def get_outlook_calendar_events(user) -> List[dict]:
    """Get calendar events from Outlook using Microsoft Graph API"""
    try:
        access_token = get_ms_access_token(user)
        if not access_token:
            return []
        
        # Get today's events
        now = datetime.utcnow()
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        
        start_date_str = start_of_day.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_date_str = end_of_day.strftime("%Y-%m-%dT%H:%M:%SZ")
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        # Get events
        url = f"https://graph.microsoft.com/v1.0/me/calendarView?startDateTime={start_date_str}&endDateTime={end_date_str}&$orderby=start/dateTime"
        response = requests.get(url, headers=headers)
        
        if response.status_code != 200:
            print(f"Graph Calendar API Error: {response.status_code} - {response.text}")
            return []
        
        data = response.json()
        events = data.get('value', [])
        
        return [
            {
                'id': event['id'],
                'summary': event.get('subject', 'No Title'),
                'description': event.get('bodyPreview', ''),
                'start': event['start'].get('dateTime', event['start'].get('date')),
                'end': event['end'].get('dateTime', event['end'].get('date')),
                'location': event.get('location', {}).get('displayName', ''),
                'attendees': [a.get('emailAddress', {}).get('address', '') for a in event.get('attendees', [])]
            }
            for event in events
        ]
    except Exception as e:
        print(f"Outlook Calendar API Error: {e}")
        return []

# Google Calendar API functions
async def get_calendar_events(credentials: Credentials) -> List[dict]:
    try:
        service = build('calendar', 'v3', credentials=credentials)
        
        # Get today's events
        now = datetime.utcnow()
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        
        events_result = service.events().list(
            calendarId='primary',
            timeMin=start_of_day.isoformat() + 'Z',
            timeMax=end_of_day.isoformat() + 'Z',
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        return [
            {
                'id': event['id'],
                'summary': event.get('summary', 'No Title'),
                'description': event.get('description', ''),
                'start': event['start'].get('dateTime', event['start'].get('date')),
                'end': event['end'].get('dateTime', event['end'].get('date')),
                'location': event.get('location', ''),
                'attendees': [a['email'] for a in event.get('attendees', [])]
            }
            for event in events
        ]
    except Exception as e:
        print(f"Calendar API Error: {e}")
        return []

# Routes
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/auth/google")
async def google_auth():
    flow = create_flow()
    flow.redirect_uri = GOOGLE_REDIRECT_URI
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true'
    )
    return {"auth_url": authorization_url}

@app.get("/auth/microsoft")
async def microsoft_auth():
    app = msal.ConfidentialClientApplication(
        MS_CLIENT_ID,
        authority=MS_AUTHORITY,
        client_credential=MS_CLIENT_SECRET
    )
    
    auth_url = app.get_authorization_request_url(
        scopes=["Mail.Read", "Calendars.Read", "User.Read"],
        redirect_uri=MS_REDIRECT_URI,
        state="microsoft_auth"
    )
    return {"auth_url": auth_url}

@app.get("/auth/google/callback")
async def google_auth_callback(code: str, request: Request):
    try:
        flow = create_flow()
        flow.redirect_uri = GOOGLE_REDIRECT_URI
        
        # Exchange code for tokens
        flow.fetch_token(code=code)
        credentials = flow.credentials
        
        # Get user info
        service = build('oauth2', 'v2', credentials=credentials)
        user_info = service.userinfo().get().execute()
        email = user_info['email']
        
        # Store in database
        db = SessionLocal()
        user = db.query(User).filter(User.email == email, User.provider == 'google').first()
        
        if not user:
            user = User(
                email=email,
                provider='google',
                access_token=credentials.token,
                refresh_token=credentials.refresh_token,
                token_expiry=credentials.expiry
            )
            db.add(user)
        else:
            user.access_token = credentials.token
            user.refresh_token = credentials.refresh_token
            user.token_expiry = credentials.expiry
        
        db.commit()
        db.close()
        
        return RedirectResponse(url="/dashboard")
        
    except Exception as e:
        print(f"Google auth callback error: {e}")
        raise HTTPException(status_code=400, detail="Google authentication failed")

@app.get("/auth/microsoft/callback")
async def microsoft_auth_callback(code: str, request: Request):
    try:
        app = msal.ConfidentialClientApplication(
            MS_CLIENT_ID,
            authority=MS_AUTHORITY,
            client_credential=MS_CLIENT_SECRET
        )
        
        # Exchange code for tokens
        result = app.acquire_token_by_authorization_code(
            code,
            scopes=["Mail.Read", "Calendars.Read", "User.Read"],
            redirect_uri=MS_REDIRECT_URI
        )
        
        if "error" in result:
            raise Exception(f"Microsoft auth error: {result.get('error_description', result['error'])}")
        
        access_token = result['access_token']
        
        # Get user info
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        user_info_response = requests.get(
            "https://graph.microsoft.com/v1.0/me",
            headers=headers
        )
        
        if user_info_response.status_code != 200:
            raise Exception("Failed to get user info from Microsoft Graph")
        
        user_info = user_info_response.json()
        email = user_info.get('mail') or user_info.get('userPrincipalName')
        
        # Store in database
        db = SessionLocal()
        user = db.query(User).filter(User.email == email, User.provider == 'microsoft').first()
        
        if not user:
            user = User(
                email=email,
                provider='microsoft',
                access_token=access_token,
                refresh_token=result.get('refresh_token'),
                token_expiry=datetime.fromtimestamp(result.get('expires_in', 0) + datetime.now().timestamp())
            )
            db.add(user)
        else:
            user.access_token = access_token
            user.refresh_token = result.get('refresh_token')
            user.token_expiry = datetime.fromtimestamp(result.get('expires_in', 0) + datetime.now().timestamp())
        
        db.commit()
        db.close()
        
        return RedirectResponse(url="/dashboard")
        
    except Exception as e:
        print(f"Microsoft auth callback error: {e}")
        raise HTTPException(status_code=400, detail="Microsoft authentication failed")

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.post("/api/summary")
async def generate_summary_api(request: SummaryRequest):
    try:
        # Get user from database (simplified - in production, use proper session management)
        db = SessionLocal()
        user = db.query(User).first()  # Get first user for demo
        
        if not user:
            raise HTTPException(status_code=401, detail="User not authenticated")
        
        emails = []
        calendar_events = []
        
        if user.provider == 'google':
            # Create Google credentials
            credentials = Credentials(
                token=user.access_token,
                refresh_token=user.refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=GOOGLE_CLIENT_ID,
                client_secret=GOOGLE_CLIENT_SECRET,
                scopes=[
                    "https://www.googleapis.com/auth/gmail.readonly",
                    "https://www.googleapis.com/auth/calendar.readonly"
                ]
            )
            
            # Get Google emails and calendar events
            emails = await get_emails(credentials, request.time_period)
            calendar_events = await get_calendar_events(credentials)
            
        elif user.provider == 'microsoft':
            # Get Microsoft emails and calendar events
            emails = await get_outlook_emails(user, request.time_period)
            calendar_events = await get_outlook_calendar_events(user)
        
        # Prepare content for summarization
        email_content = "\n\n".join([
            f"From: {email['from']}\nSubject: {email['subject']}\nBody: {email['body']}"
            for email in emails
        ])
        
        calendar_content = "\n\n".join([
            f"Event: {event['summary']}\nTime: {event['start']} - {event['end']}\nLocation: {event['location']}\nDescription: {event['description']}"
            for event in calendar_events
        ])
        
        # Generate summaries
        email_summary = await generate_summary(email_content, "emails") if email_content else "No emails found for the selected period."
        calendar_summary = await generate_summary(calendar_content, "calendar events") if calendar_content else "No calendar events found for today."
        
        # Store summary in database
        summary = Summary(
            user_id=user.id,
            time_period=request.time_period,
            email_summary=email_summary,
            calendar_summary=calendar_summary,
            email_count=len(emails),
            event_count=len(calendar_events)
        )
        db.add(summary)
        db.commit()
        db.close()
        
        return SummaryResponse(
            email_summary=email_summary,
            calendar_summary=calendar_summary,
            email_count=len(emails),
            event_count=len(calendar_events),
            time_period=request.time_period
        )
        
    except Exception as e:
        print(f"Summary generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/history")
async def get_summary_history():
    db = SessionLocal()
    summaries = db.query(Summary).order_by(Summary.created_at.desc()).limit(10).all()
    db.close()
    
    return [
        {
            "id": summary.id,
            "time_period": summary.time_period,
            "email_count": summary.email_count,
            "event_count": summary.event_count,
            "created_at": summary.created_at.isoformat()
        }
        for summary in summaries
    ]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
