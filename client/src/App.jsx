import { useState, useEffect } from 'react'
import { 
  Mail, 
  Calendar, 
  RefreshCw, 
  Loader2, 
  CheckCircle, 
  AlertCircle,
  Clock,
  Users,
  MapPin,
  Sparkles
} from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = 'http://localhost:5000/api'

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [timePeriod, setTimePeriod] = useState('today')
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    // Check if user is authenticated (you can implement token storage)
    const token = localStorage.getItem('google_token')
    if (token) {
      setIsAuthenticated(true)
    }
  }, [])

  const handleGoogleAuth = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/auth/google`)
      window.location.href = response.data.authUrl
    } catch (error) {
      setError('Failed to initiate Google authentication')
    }
  }

  const handleAuthCallback = async (code) => {
    try {
      const response = await axios.post(`${API_BASE_URL}/auth/google/callback`, { code })
      if (response.data.success) {
        setIsAuthenticated(true)
        localStorage.setItem('google_token', 'authenticated') // In production, store actual token
        setError(null)
      }
    } catch (error) {
      setError('Authentication failed')
    }
  }

  const generateSummary = async () => {
    setIsLoading(true)
    setError(null)
    
    try {
      const response = await axios.get(`${API_BASE_URL}/summary?timePeriod=${timePeriod}`)
      setSummary(response.data)
    } catch (error) {
      setError(error.response?.data?.error || 'Failed to generate summary')
    } finally {
      setIsLoading(false)
    }
  }

  // Handle OAuth callback
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search)
    const code = urlParams.get('code')
    if (code) {
      handleAuthCallback(code)
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname)
    }
  }, [])

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
        <div className="card max-w-md w-full text-center">
          <div className="mb-8">
            <div className="mx-auto w-16 h-16 bg-primary-100 rounded-full flex items-center justify-center mb-4">
              <Sparkles className="w-8 h-8 text-primary-600" />
            </div>
            <h1 className="text-3xl font-bold text-gray-900 mb-2">Inbox AI</h1>
            <p className="text-gray-600">AI-powered email and calendar summarization</p>
          </div>
          
          <button 
            onClick={handleGoogleAuth}
            className="btn-primary w-full flex items-center justify-center gap-2"
          >
            <Mail className="w-5 h-5" />
            Connect with Google
          </button>
          
          {error && (
            <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg flex items-center gap-2 text-red-700">
              <AlertCircle className="w-4 h-4" />
              {error}
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center gap-3">
              <Sparkles className="w-8 h-8 text-primary-600" />
              <h1 className="text-xl font-semibold text-gray-900">Inbox AI</h1>
            </div>
            
            <div className="flex items-center gap-4">
              <select 
                value={timePeriod}
                onChange={(e) => setTimePeriod(e.target.value)}
                className="input-field w-auto"
              >
                <option value="today">Today</option>
                <option value="week">This Week</option>
                <option value="month">This Month</option>
              </select>
              
              <button 
                onClick={generateSummary}
                disabled={isLoading}
                className="btn-primary flex items-center gap-2"
              >
                {isLoading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <RefreshCw className="w-4 h-4" />
                )}
                Generate Summary
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg flex items-center gap-2 text-red-700">
            <AlertCircle className="w-5 h-5" />
            {error}
          </div>
        )}

        {isLoading && (
          <div className="text-center py-12">
            <Loader2 className="w-8 h-8 animate-spin mx-auto mb-4 text-primary-600" />
            <p className="text-gray-600">Generating your summary...</p>
          </div>
        )}

        {summary && !isLoading && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Email Summary */}
            <div className="card">
              <div className="flex items-center gap-3 mb-6">
                <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
                  <Mail className="w-5 h-5 text-blue-600" />
                </div>
                <div>
                  <h2 className="text-xl font-semibold text-gray-900">Email Summary</h2>
                  <p className="text-sm text-gray-500">{summary.emailCount} emails processed</p>
                </div>
              </div>
              
              <div className="prose prose-sm max-w-none">
                <div className="whitespace-pre-wrap text-gray-700 leading-relaxed">
                  {summary.emailSummary}
                </div>
              </div>
            </div>

            {/* Calendar Summary */}
            <div className="card">
              <div className="flex items-center gap-3 mb-6">
                <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
                  <Calendar className="w-5 h-5 text-green-600" />
                </div>
                <div>
                  <h2 className="text-xl font-semibold text-gray-900">Today's Schedule</h2>
                  <p className="text-sm text-gray-500">{summary.eventCount} events today</p>
                </div>
              </div>
              
              <div className="prose prose-sm max-w-none">
                <div className="whitespace-pre-wrap text-gray-700 leading-relaxed">
                  {summary.calendarSummary}
                </div>
              </div>
            </div>
          </div>
        )}

        {!summary && !isLoading && (
          <div className="text-center py-12">
            <div className="mx-auto w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mb-4">
              <Sparkles className="w-8 h-8 text-gray-400" />
            </div>
            <h3 className="text-lg font-medium text-gray-900 mb-2">Ready to get started?</h3>
            <p className="text-gray-600 mb-6">
              Click "Generate Summary" to get an AI-powered summary of your emails and calendar events.
            </p>
            <button 
              onClick={generateSummary}
              className="btn-primary"
            >
              Generate Summary
            </button>
          </div>
        )}
      </main>
    </div>
  )
}

export default App
