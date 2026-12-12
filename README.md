<div align="center">
<img width="1200" height="475" alt="GHBanner" src="https://ai.google.dev/static/site-assets/images/share-ais-513315318.png" />
</div>

# Run and deploy your AI Studio app

This contains everything you need to run your app locally.

View your app in AI Studio: https://ai.studio/apps/f03f18d6-543c-4d86-ba10-d20f3bd59dee

## Run Locally

**Prerequisites:**  Node.js


1. Install dependencies:
   `npm install`
2. Set the `GEMINI_API_KEY` in [.env.local](.env.local) to your Gemini API key
3. Run the app:
   `npm run dev`

PDF uploads are sent to Gemini for question generation and review. The API key stays on the server. Use the Vite dev server or local preview for the built-in API. A static deployment needs a server that implements the same POST /api/pdf-questions endpoint to use Gemini. The server running the API needs outbound HTTPS access to `generativelanguage.googleapis.com:443`. Run `Test-NetConnection generativelanguage.googleapis.com -Port 443` from the Windows host running the server to check its TCP connection. Uploaded PDFs require a deck generated and reviewed by Gemini.
