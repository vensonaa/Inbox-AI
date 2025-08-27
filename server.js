const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const rateLimit = require('express-rate-limit');
const { google } = require('googleapis');
const OpenAI = require('openai');
const moment = require('moment');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 5000;

// Security middleware
app.use(helmet());
app.use(cors());
app.use(express.json());

// Rate limiting
const limiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100 // limit each IP to 100 requests per windowMs
});
app.use(limiter);

// Initialize OpenAI
const openai = new OpenAI({
  apiKey: process.env.OPENAI_API_KEY,
});

// Google OAuth2 setup
const oauth2Client = new google.auth.OAuth2(
  process.env.GOOGLE_CLIENT_ID,
  process.env.GOOGLE_CLIENT_SECRET,
  process.env.GOOGLE_REDIRECT_URI
);

// Gmail API setup
const gmail = google.gmail({ version: 'v1', auth: oauth2Client });

// Calendar API setup
const calendar = google.calendar({ version: 'v3', auth: oauth2Client });

// AI Summarization function
async function generateSummary(content, type) {
  try {
    const prompt = type === 'email' 
      ? `Summarize the following emails in a concise, actionable format. Group by sender and highlight key points, deadlines, and action items:\n\n${content}`
      : `Summarize the following calendar events for today. Highlight important meetings, deadlines, and provide a brief overview of the day's schedule:\n\n${content}`;

    const completion = await openai.chat.completions.create({
      model: "gpt-3.5-turbo",
      messages: [
        {
          role: "system",
          content: "You are a helpful assistant that creates concise, actionable summaries of emails and calendar events."
        },
        {
          role: "user",
          content: prompt
        }
      ],
      max_tokens: 500,
      temperature: 0.3,
    });

    return completion.choices[0].message.content;
  } catch (error) {
    console.error('OpenAI API Error:', error);
    throw new Error('Failed to generate summary');
  }
}

// Get emails for specified time period
async function getEmails(timePeriod) {
  try {
    let query = '';
    const now = new Date();
    
    switch (timePeriod) {
      case 'today':
        const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
        query = `after:${Math.floor(today.getTime() / 1000)}`;
        break;
      case 'week':
        const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
        query = `after:${Math.floor(weekAgo.getTime() / 1000)}`;
        break;
      case 'month':
        const monthAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
        query = `after:${Math.floor(monthAgo.getTime() / 1000)}`;
        break;
      default:
        query = `after:${Math.floor(now.getTime() / 1000) - 24 * 60 * 60}`; // Last 24 hours
    }

    const response = await gmail.users.messages.list({
      userId: 'me',
      q: query,
      maxResults: 50
    });

    const emails = [];
    if (response.data.messages) {
      for (const message of response.data.messages) {
        const email = await gmail.users.messages.get({
          userId: 'me',
          id: message.id
        });
        
        const headers = email.data.payload.headers;
        const subject = headers.find(h => h.name === 'Subject')?.value || 'No Subject';
        const from = headers.find(h => h.name === 'From')?.value || 'Unknown Sender';
        const date = headers.find(h => h.name === 'Date')?.value || '';
        
        let body = '';
        if (email.data.payload.parts) {
          const textPart = email.data.payload.parts.find(part => part.mimeType === 'text/plain');
          if (textPart && textPart.body.data) {
            body = Buffer.from(textPart.body.data, 'base64').toString('utf-8');
          }
        } else if (email.data.payload.body.data) {
          body = Buffer.from(email.data.payload.body.data, 'base64').toString('utf-8');
        }

        emails.push({
          id: message.id,
          subject,
          from,
          date,
          body: body.substring(0, 500) // Limit body length
        });
      }
    }

    return emails;
  } catch (error) {
    console.error('Gmail API Error:', error);
    throw new Error('Failed to fetch emails');
  }
}

// Get calendar events for today
async function getCalendarEvents() {
  try {
    const now = new Date();
    const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const endOfDay = new Date(startOfDay.getTime() + 24 * 60 * 60 * 1000);

    const response = await calendar.events.list({
      calendarId: 'primary',
      timeMin: startOfDay.toISOString(),
      timeMax: endOfDay.toISOString(),
      singleEvents: true,
      orderBy: 'startTime'
    });

    return response.data.items.map(event => ({
      id: event.id,
      summary: event.summary || 'No Title',
      description: event.description || '',
      start: event.start.dateTime || event.start.date,
      end: event.end.dateTime || event.end.date,
      location: event.location || '',
      attendees: event.attendees?.map(a => a.email) || []
    }));
  } catch (error) {
    console.error('Calendar API Error:', error);
    throw new Error('Failed to fetch calendar events');
  }
}

// Routes
app.get('/api/auth/google', (req, res) => {
  const scopes = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/calendar.readonly'
  ];
  
  const authUrl = oauth2Client.generateAuthUrl({
    access_type: 'offline',
    scope: scopes,
  });
  
  res.json({ authUrl });
});

app.post('/api/auth/google/callback', async (req, res) => {
  try {
    const { code } = req.body;
    const { tokens } = await oauth2Client.getToken(code);
    oauth2Client.setCredentials(tokens);
    
    res.json({ success: true, message: 'Authentication successful' });
  } catch (error) {
    console.error('Auth callback error:', error);
    res.status(500).json({ error: 'Authentication failed' });
  }
});

app.get('/api/summary', async (req, res) => {
  try {
    const { timePeriod = 'today' } = req.query;
    
    // Get emails and calendar events
    const [emails, calendarEvents] = await Promise.all([
      getEmails(timePeriod),
      getCalendarEvents()
    ]);

    // Prepare content for summarization
    const emailContent = emails.map(email => 
      `From: ${email.from}\nSubject: ${email.subject}\nBody: ${email.body}\n---`
    ).join('\n');

    const calendarContent = calendarEvents.map(event => 
      `Event: ${event.summary}\nTime: ${event.start} - ${event.end}\nLocation: ${event.location}\nDescription: ${event.description}\n---`
    ).join('\n');

    // Generate summaries
    const [emailSummary, calendarSummary] = await Promise.all([
      generateSummary(emailContent, 'email'),
      generateSummary(calendarContent, 'calendar')
    ]);

    res.json({
      emailSummary,
      calendarSummary,
      emailCount: emails.length,
      eventCount: calendarEvents.length,
      timePeriod
    });

  } catch (error) {
    console.error('Summary generation error:', error);
    res.status(500).json({ error: error.message });
  }
});

app.get('/api/health', (req, res) => {
  res.json({ status: 'OK', timestamp: new Date().toISOString() });
});

app.listen(PORT, () => {
  console.log(`Server running on port ${PORT}`);
});
