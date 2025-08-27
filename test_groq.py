#!/usr/bin/env python3
"""
Test script for Groq API integration
"""
import os
import asyncio
import groq
from dotenv import load_dotenv

load_dotenv()

async def test_groq():
    """Test Groq API with a simple summarization request"""
    try:
        # Initialize Groq client
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            print("❌ GROQ_API_KEY not found in environment variables")
            print("Please set GROQ_API_KEY in your .env file")
            return
            
        client = groq.Groq(api_key=api_key)
        
        # Test content
        test_content = """
        From: john@example.com
        Subject: Project Update Meeting
        Body: Hi team, we need to schedule a meeting to discuss the Q4 project updates. 
        Please let me know your availability for this week.
        
        From: sarah@example.com
        Subject: Budget Review
        Body: The budget review is due by Friday. Please submit your department reports by EOD Wednesday.
        """
        
        # Create completion
        response = await client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[
                {
                    "role": "system", 
                    "content": "You are a helpful assistant that creates concise, actionable summaries."
                },
                {
                    "role": "user", 
                    "content": f"Summarize the following emails in a concise, actionable format:\n\n{test_content}"
                }
            ],
            max_tokens=300,
            temperature=0.3,
        )
        
        print("✅ Groq API test successful!")
        print(f"Model: {response.model}")
        print(f"Usage: {response.usage}")
        print(f"Summary: {response.choices[0].message.content}")
        
    except Exception as e:
        print(f"❌ Groq API test failed: {e}")
        print("Make sure you have:")
        print("1. Set GROQ_API_KEY in your .env file")
        print("2. Have a valid Groq API key from https://console.groq.com/")

if __name__ == "__main__":
    asyncio.run(test_groq())
