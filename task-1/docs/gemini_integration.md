# Academic assistant

Students can open Academic Chatbot from the sidebar or floating button. POST /api/student/ask accepts only a question and uses the signed-in student's enrollment for scores, rank, study priorities and forecasts. The student endpoint keeps the leaderboard on the server. It uses the same Gemini settings and explanation checks as faculty chat. Students cannot use the faculty chat endpoint.

For local development, the chatbot also reads GEMINI_API_KEY, GEMINI_MODEL and GEMINI_ENABLED from the workspace .env one directory above task-1. Server settings take precedence. The workspace file cannot authorize processing of institutional records. The CIA comparison shortcut requests an explanation when both averages are available.

The React panel calls POST /api/academic/ask only when a teacher submits a question. It sends the current section and, on a profile, the authorized student ID. The backend checks the session, class grants and chat preferences on each request. Class and student calculations come from the same services as the dashboard. The panel keeps messages in memory and clears them on a context change or sign-out.

Use the existing private GEMINI_API_KEY, GEMINI_MODEL and GEMINI_ENABLED=true server settings. GEMINI_REAL_DATA_APPROVED defaults to false. Enable processing for institutional records only with authorization. No key belongs in a frontend variable, a URL, a screenshot or a commit.

Numerical responses use Python calculations. For supported explanations the server sends a curated academic request with normalized percentages or an allowlisted concept. Names, register numbers, raw teacher questions, imported text and biodata are excluded. Structured output passes through the existing evidence validator and topic checks. Missing configuration, rate limits, invalid output and service failures leave local calculations available. The assistant cannot change marks. Topic filters are heuristic and may reject legitimate questions. Use the displayed academic context for follow-ups.

The legacy statistical discussion API is retained for compatibility. Its signed analysis context, history and provider request format are separate from the dashboard assistant. Review external processing and retention policies before institutional use.
