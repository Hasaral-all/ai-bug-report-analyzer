# AI-Powered Software Bug Report Analyzer

A Python command-line app that uses the Gemini API to analyze bug reports.

## Features
- Bug category and severity detection
- Test case generation (positive, negative, boundary)

## Setup
1. `python -m venv .venv`
2. `.venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. Create a `.env` file with `GEMINI_API_KEY=your_key`
5. `python main.py`

## Note
AI output can vary between runs. Review it before use.