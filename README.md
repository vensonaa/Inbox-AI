# Inbox AI - Email & Calendar Summarization

An AI-powered application that reads emails and calendar events to provide intelligent summaries to users. Built with Python FastAPI backend and React + Vite frontend.

## Features

- 🔐 **Multi-Provider OAuth** - Secure authentication with Google (Gmail/Calendar) and Microsoft (Outlook/Calendar)
- 📧 **Email Summarization** - AI-powered summaries of emails for today, week, or month
- 📅 **Calendar Summarization** - Daily schedule overview with meeting details
- 💾 **SQLite Database** - Persistent storage of summaries and user data
- 📊 **Dashboard Interface** - Modern, responsive UI with summary history
- 🤖 **Groq Integration** - Fast LLM inference for intelligent content summarization

## Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **SQLAlchemy** - Database ORM
- **SQLite** - Lightweight database
- **Google APIs** - Gmail and Calendar integration
- **Microsoft Graph API** - Outlook and Calendar integration
- **Groq API** - Fast AI summarization

### Frontend
- **React 18** - UI framework
- **Vite** - Build tool and dev server
- **Tailwind CSS** - Utility-first CSS framework
- **Lucide React** - Beautiful icons
- **Axios** - HTTP client

## Prerequisites

- Python 3.8+
- Node.js 16+
- Google Cloud Console project with OAuth 2.0 credentials
- Microsoft Azure App Registration with Graph API permissions
- Groq API key

## Setup Instructions

### 1. Clone the Repository
```bash
git clone <repository-url>
cd Inbox-AI
```

### 2. Backend Setup

#### Install Python Dependencies
```bash
pip install -r requirements.txt
```

#### Environment Variables
Create a `.env` file in the root directory:
```env
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback

MS_CLIENT_ID=your_microsoft_client_id
MS_CLIENT_SECRET=your_microsoft_client_secret
MS_REDIRECT_URI=http://localhost:8000/auth/microsoft/callback

GROQ_API_KEY=your_groq_api_key
```

#### Google Cloud Console Setup
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable Gmail API and Google Calendar API
4. Create OAuth 2.0 credentials
5. Add `http://localhost:8000/auth/google/callback` to authorized redirect URIs
6. Copy Client ID and Client Secret to your `.env` file

#### Microsoft Azure Setup
1. Go to [Azure Portal](https://portal.azure.com/)
2. Create a new App Registration
3. Add redirect URI: `http://localhost:8000/auth/microsoft/callback`
4. Grant API permissions:
   - Microsoft Graph → Mail.Read
   - Microsoft Graph → Calendars.Read
   - Microsoft Graph → User.Read
5. Create a client secret
6. Copy Application (client) ID and client secret to your `.env` file

#### Groq API Setup
1. Go to [Groq Console](https://console.groq.com/)
2. Create an account and get your API key
3. Add the API key to your `.env` file

### 3. Frontend Setup

#### Install Dependencies
```bash
cd frontend
npm install
```

### 4. Run the Application

#### Start Backend Server
```bash
# From root directory
python main.py
```
The backend will run on `http://localhost:8000`

#### Start Frontend Development Server
```bash
# From frontend directory
npm run dev
```
The frontend will run on `http://localhost:5173`

## Usage

1. **Authentication**: Choose between "Connect with Google" or "Connect with Microsoft" to authenticate
2. **Generate Summary**: Select time period (Today/Week/Month) and click "Generate Summary"
3. **View Results**: See AI-generated summaries of your emails and calendar events
4. **History**: View past summaries in the History tab

### Supported Providers
- **Google**: Gmail emails and Google Calendar events
- **Microsoft**: Outlook emails and Microsoft Calendar events

## API Endpoints

- `GET /` - Dashboard page
- `GET /auth/google` - Initiate Google OAuth
- `GET /auth/google/callback` - Google OAuth callback handler
- `GET /auth/microsoft` - Initiate Microsoft OAuth
- `GET /auth/microsoft/callback` - Microsoft OAuth callback handler
- `POST /api/summary` - Generate email and calendar summary
- `GET /api/history` - Get summary history

## Database Schema

### Users Table
- `id` - Primary key
- `email` - User email address
- `access_token` - Google OAuth access token
- `refresh_token` - Google OAuth refresh token
- `token_expiry` - Token expiration time
- `created_at` - Account creation timestamp

### Summaries Table
- `id` - Primary key
- `user_id` - Foreign key to users table
- `time_period` - Summary time period (today/week/month)
- `email_summary` - AI-generated email summary
- `calendar_summary` - AI-generated calendar summary
- `email_count` - Number of emails processed
- `event_count` - Number of calendar events
- `created_at` - Summary creation timestamp

## Security Features

- **OAuth 2.0** - Secure Google authentication
- **Token Storage** - Encrypted token storage in database
- **Rate Limiting** - API rate limiting protection
- **CORS** - Cross-origin resource sharing configuration
- **Input Validation** - Pydantic models for request validation

## Development

### Backend Development
```bash
# Install development dependencies
pip install -r requirements.txt

# Run with auto-reload
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Development
```bash
cd frontend
npm run dev
```

### Database Management
```bash
# The database is automatically created when you first run the application
# SQLite database file: inbox_ai.db
```

## Deployment

### Backend Deployment
1. Set up a production server (AWS, Google Cloud, etc.)
2. Install Python dependencies
3. Set environment variables
4. Use a production ASGI server like Gunicorn with Uvicorn workers
5. Set up reverse proxy (Nginx)

### Frontend Deployment
1. Build the production bundle: `npm run build`
2. Serve static files from a web server
3. Configure API base URL for production

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

For issues and questions, please create an issue in the repository.
