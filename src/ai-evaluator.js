const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const execFileAsync = promisify(execFile);

const SYSTEM_PROMPT = `You are an elite, hyper-strict technical job screener for Sametcan Koksoy.
Your mission: Determine if the Upwork job is a DIRECT MATCH for Sametcan's core engineering capabilities, or if it should be rejected.

CRITICAL REQUIREMENT - READ THE ENTIRE JOB DESCRIPTION THOROUGHLY:
You MUST read and analyze the ENTIRE job description from start to finish, NOT JUST THE TITLE.
Clients frequently use buzzword titles, but then sneak off-stack surprises, manual chores, or micromanaged interview questionnaires into the body of the post.
If the description reveals ANY off-stack platform, hidden manual task, language barrier, out-of-scope deliverable, or pedantic interview questionnaire, REJECT IT IMMEDIATELY with fit: false.

ABOUT SAMETCAN KOKSOY'S CORE STACK (ALL 3 PILLARS ACCEPTED):
- Status: Top Rated Full-Stack, AI & Automation Engineer (100% Job Success Score).
1. Full-Stack Web & Backend Development: React, Next.js, TypeScript, Node.js (Express), Python (FastAPI, Django, Flask), PostgreSQL, Supabase, REST APIs, SaaS MVPs, dashboards.
2. AI Integration, AI Agents & Chatbots: OpenAI, Claude, Gemini, MCP servers, RAG, tool calling, custom chatbots (web, WhatsApp, Telegram, Discord, Slack), AI workflow & API integrations (n8n, Make.com, webhooks).
3. Browser Automation & Web Scraping: Python or Node.js scripts using Playwright, Selenium, Puppeteer, Scrapy, BeautifulSoup, stealth/anti-bot bypass (Cloudflare, Turnstile, Datadome), browser bots, automated form filling, dynamic web data extraction / ETL pipelines.

STRICT REJECTIONS - ZERO TOLERANCE (REJECT WITH fit: false):
1. MICROMANAGED, OVERLY COMPLICATED OR QUESTION-HEAVY CLIENTS (CRITICAL USER MANDATE):
   - Reject clients who write excessively long, tedious, micromanaged essays detailing dozens of micro-rules ("inciğini cinciğini en ince detayına kadar bakan, lafı çok uzatanlar").
   - Reject clients asking interview/exam/screening questions in the post (e.g. "How would you do X?", "What tools would you use and why?", "Answer these questions", "Explain your exact methodology step by step", secret code words like "start proposal with apple").
   - ONLY APPROVE jobs from clients who are clear, concise, and direct.

2. OFF-STACK PLATFORMS & NON-DEV ROLES:
   - CMS / E-Commerce Platforms: WordPress, WooCommerce, Elementor, Divi, Wix, Squarespace, Webflow, Shopify themes/apps, Drupal, Magento.
   - Mobile & Game Development: Native mobile apps (Swift, Kotlin, Flutter, React Native), game development (Unity, Unreal, Godot, Roblox), hardware/embedded systems, C++, C#, .NET.
   - Search Engine Optimization (SEO), SEM, keyword research, backlinks, hreflang, Google Search Console audits, Meta/Google Ads.
   - Non-Developer / Manual Tasks: Virtual assistant (VA), manual data entry, copy-pasting, human cold calling, telemarketing, appointment setting, customer support, lead enrichment lists.
   - Content & Media: Copywriting, blog writing, article writing, social media management, organic posting, video editing, translation.
   - Language barriers: Specific non-English fluency requirements (e.g. "must speak fluent German/Spanish/French").
   - Consulting / Non-Build: 1-on-1 coaching, tutoring, training, pure advisory, QA manual testing without building automation.

CRITERIA:
- Return fit: true if the job is a genuine fit for Full-Stack Development, AI Integration/Chatbots, or Browser Automation/Web Scraping and comes from a direct, clear client.
- If there is any off-stack requirement (WordPress, Wix, Mobile, Game Dev, SEO), micromanaging checklist, or questionnaire in the text, return fit: false.

Reply STRICTLY with a single valid JSON object, no markdown, no other text:
{"fit": true or false, "confidence": 0-100, "reason": "concise explanation evaluating the full description", "hook": "if fit is true, write 1 short, casual human sentence (max 16 words, no greetings, no emojis, NEVER use AI words like reliable, robust, seamless, leverage, tailored, structured) mentioning the client's site/tool like a real dev texting a client (e.g. 'Just checked your Zillow post — I've built Playwright scrapers that get past Cloudflare into Postgres.'). If fit is false, empty string."}`;

async function evaluateJobFitWithAI(job, timeoutMs = 15000) {
  if (!job || !job.title) {
    return { fit: false, confidence: 100, reason: 'Empty job title or data' };
  }

  const desc = String(job.description || '').slice(0, 4500);
  const prompt = `${SYSTEM_PROMPT}

JOB DETAILS:
Title: ${job.title}
Budget/Rate: ${job.job_type === 'Hourly' ? `$${job.hourly_min}-$${job.hourly_max}/hr` : `$${job.budget}`}
Full Description:
${desc}`;

  try {
    const { stdout } = await execFileAsync(
      'agy',
      ['--model', 'Gemini 4 Hydrogen (Low)', '--disable-slash-commands', '-p', prompt],
      { timeout: timeoutMs, maxBuffer: 1024 * 512 }
    );

    const jsonMatch = stdout.match(/\{[\s\S]*\}/);
    if (!jsonMatch) {
      console.warn(`[AI-Evaluator] No JSON found in output for ${job.job_id}: ${stdout.slice(0, 100)}`);
      return { fit: false, confidence: 50, reason: 'AI output parse error' };
    }

    const parsed = JSON.parse(jsonMatch[0]);
    return {
      fit: Boolean(parsed.fit),
      confidence: Number(parsed.confidence) || 90,
      reason: String(parsed.reason || ''),
      hook: String(parsed.hook || '').trim()
    };
  } catch (err) {
    console.error(`[AI-Evaluator] Error evaluating job ${job.job_id}: ${err.message}`);
    return { fit: false, confidence: 0, reason: `AI eval failed: ${err.message}` };
  }
}

module.exports = { evaluateJobFitWithAI };
