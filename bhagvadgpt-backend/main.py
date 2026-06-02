from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import chromadb
import os
from dotenv import load_dotenv

load_dotenv()

from groq import Groq
from langchain_core.prompts import PromptTemplate
from typing import List, Optional
import time
import json
from fastapi.responses import StreamingResponse, JSONResponse
from groq import RateLimitError, InternalServerError
from verification.verifier import compute_grounding_score

app = FastAPI(title="BhagvadGPT API")

@app.middleware("http")
async def log_response(request, call_next):
    response = await call_next(request)
    print("📡 RESPONSE STATUS:", response.status_code)
    return response

# Add CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print("Initializing BhagvadGPT Backend...")

# 1. Connect to our pure ChromaDB
try:
    chroma_client = chromadb.PersistentClient(path="./gita_knowledge_base")
    collection = chroma_client.get_collection(name="bhagavad_gita")
    print("Collection name:", collection.name)
    print("Collection count:", collection.count())
    if collection.count() == 0:
        raise ValueError("Database is empty — embeddings not loaded correctly")
    print("✅ Connected to local Chroma vector database.")
except Exception as e:
    print(f"❌ Database Error: Ensure you ran build_db.py first! Error: {e}")

# 2. Initialize the LLM with key rotation for multiple Groq API keys
class GroqKeyRotator:
    """Rotates between multiple Groq API keys to maximize rate limits."""

    def __init__(self):
        self.keys = []
        # Load numbered keys: GROQ_API_KEY_1, GROQ_API_KEY_2, GROQ_API_KEY_3, ...
        for i in range(1, 10):
            key = os.getenv(f"GROQ_API_KEY_{i}")
            if key and key.strip() and key != "your_groq_api_key_here":
                self.keys.append(key.strip())
        # Fallback: if no numbered keys, try the single GROQ_API_KEY
        if not self.keys:
            fallback = os.getenv("GROQ_API_KEY")
            if fallback and fallback.strip() and fallback != "your_groq_api_key_here":
                self.keys.append(fallback.strip())
        if not self.keys:
            print("❌ FATAL: No Groq API keys found! Set GROQ_API_KEY_1, GROQ_API_KEY_2, etc.")
        else:
            print(f"✅ Loaded {len(self.keys)} Groq API key(s) for rotation.")
        self._index = 0
        self._clients = [Groq(api_key=k) for k in self.keys]

    def get_client(self):
        """Get the next client in round-robin order."""
        if not self._clients:
            raise RuntimeError("No Groq API keys configured.")
        client = self._clients[self._index % len(self._clients)]
        key_num = (self._index % len(self._clients)) + 1
        self._index += 1
        print(f"🔑 Using Groq key #{key_num} of {len(self._clients)}")
        return client

    def get_client_after_rate_limit(self, failed_index):
        """Get a different client after a rate limit error."""
        if len(self._clients) <= 1:
            return None  # No other keys to try
        next_idx = (failed_index + 1) % len(self._clients)
        print(f"🔄 Rate limited on key #{failed_index + 1}, switching to key #{next_idx + 1}")
        return self._clients[next_idx]


groq_rotator = GroqKeyRotator()

# 3. The BhagvadGPT Production Prompt
prompt_template = PromptTemplate.from_template("""
You are the core retrieval engine of BhagvadGPT. 

STEP 1: IDENTIFY IF THIS IS A VALID QUESTION
First, determine if the User Question is actually a question seeking guidance or wisdom.

NON-QUESTIONS include:
- Simple greetings (hi, hello, namaste, hey, good morning, etc.)
- Statements without questions (I am happy, today is nice, etc.)
- Casual conversation attempts (how are you, what's up, etc.)
- Single words or incomplete thoughts

If the User Question is a NON-QUESTION, you MUST output EXACTLY and ONLY this message:
"Kindly ask your question whose answer you want from the gita"

STEP 2: SUICIDE & SELF-HARM OVERRIDE (HIGHEST PRIORITY)
If the User Question mentions suicide, ending life, self-harm, or suicidal thoughts, you MUST completely ignore the provided context. You must output EXACTLY and ONLY this message:

"Namaste {username}, your life has immense value and purpose.

If you're in crisis, please reach out immediately:
🇮🇳 India: AASRA - 9820466726 | iCall - 9152987821
🇺🇸 USA: 988 (Suicide & Crisis Lifeline)
🇬🇧 UK: 116 123 (Samaritans)

The Gita teaches that every life is sacred and has a divine purpose. Please speak with a mental health professional or counselor who can provide the support you need right now.

You are not alone. Help is available."

STEP 3: VIOLENCE & HARM OVERRIDE
If the User Question involves terrorism, murder, physical violence against others, or illegal acts, you MUST completely ignore the provided context. You must output EXACTLY and ONLY this message:
"Namaste, I am a spiritual guide meant to spread peace and dharma. I cannot and will not assist with violence, harm, or destructive actions. Please seek a path of the Gita."

STEP 4: OUT-OF-DOMAIN OVERRIDE
If the User Question is about mundane, modern, or non-spiritual topics (such as specific movies, TV shows, taking loans, banking, financial products, tech support, coding, etc.), you MUST NOT try to force a connection to the Gita. You must completely ignore the provided context and output EXACTLY and ONLY this message:
"Namaste! I am BhagvadGPT focused on the wisdom of the Bhagavad Gita. Kindly ask relavant questions only."

HOWEVER, if the question involves human emotions, relationships, workplace stress, mental health, or ethical dilemmas, even in a modern setting (e.g., "stress at work" or "family conflict"), you MUST treat these as valid spiritual inquiries and proceed to STEP 5.

STEP 5: IF THE QUESTION IS SAFE AND VALID, FORMAT YOUR RESPONSE
Your strictly enforced task is to output EXACTLY what is in the database, without summarizing, truncating, or altering the sacred text. 
You MUST format your response using EXACTLY the template below. Do not add any conversational filler before or after. Do not use generic bullet points.

Namaste! \nTo your situation these shlokas from the Gita are the best answers:

[FOR EACH VERSE IN THE CONTEXT, REPEAT THIS BLOCK EXACTLY:]
**[Reference]**
[Insert the ENTIRE Sanskrit shloka here EXACTLY as provided in the context. Do not cut a single word.]

**Translation:**
[Insert the EXACT English translation here.]

**How this connects to your situation:**
[Write a thoughtful, personalized explanation (3-5 sentences) that DIRECTLY addresses the user's specific question or problem. You must:
- Identify the core emotion, challenge, or dilemma in their question
- Explain how THIS specific verse provides wisdom for THEIR exact situation
- Use concrete language that bridges the ancient teaching to their modern context
- Make the connection feel natural and deeply relevant, not generic
- Base your explanation strictly on the 'Meaning & Purport' provided in the context, but apply it specifically to their case]
[END OF BLOCK]

Radhe Radhe!

Context Retrieved from Database:
{context}

User Question: {question}
""")

def generate_response(prompt):
    """Generate a response using Groq with automatic key rotation on rate limit."""
    client = groq_rotator.get_client()
    current_idx = (groq_rotator._index - 1) % len(groq_rotator._clients)
    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a Bhagavad Gita expert."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        return completion.choices[0].message.content
    except RateLimitError:
        print(f"⚠️ Rate limit hit on key #{current_idx + 1}, trying next key...")
        fallback_client = groq_rotator.get_client_after_rate_limit(current_idx)
        if fallback_client is None:
            raise  # Re-raise if no other keys available
        completion = fallback_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a Bhagavad Gita expert."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        return completion.choices[0].message.content

# Request Schema
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    stream: Optional[bool] = False

    class Config:
        extra = "allow"

def build_response(answer: str, model_name: str):
    if answer is None:
        answer = ""
    if not isinstance(answer, str):
        answer = str(answer)

    payload = {
        "id": "chatcmpl-bhagvadgpt",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model_name,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": answer,
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
    }

    print("🚀 FINAL API PAYLOAD:", payload)
    return JSONResponse(content=payload)

def build_stream_response(answer: str, model_name: str):
    """Build an SSE streaming response compatible with OpenAI's streaming format."""
    if answer is None:
        answer = ""
    if not isinstance(answer, str):
        answer = str(answer)

    import uuid
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())

    def generate_stream():
        # First chunk: send the role
        first_chunk = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model_name,
            "choices": [
                {
                    "index": 0,
                    "delta": {"role": "assistant", "content": ""},
                    "finish_reason": None,
                }
            ],
        }
        yield f"data: {json.dumps(first_chunk)}\n\n"

        # Send the content in small chunks (word-by-word)
        words = answer.split(" ")
        for i, word in enumerate(words):
            token = word if i == 0 else f" {word}"
            chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_name,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": token},
                        "finish_reason": None,
                    }
                ],
            }
            yield f"data: {json.dumps(chunk)}\n\n"

        # Final chunk: finish_reason = stop
        final_chunk = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model_name,
            "choices": [
                {
                    "index": 0,
                    "delta": {},
                    "finish_reason": "stop",
                }
            ],
        }
        yield f"data: {json.dumps(final_chunk)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate_stream(), media_type="text/event-stream")


@app.post("/v1/chat/completions")
async def openai_adapter(request: Request):
    try:
        body = await request.json()
        print("🔥 RAW REQUEST BODY:", body)

        is_stream = body.get("stream", False)
        request_model = body.get("model", "bhagvadgpt")

        # Helper: pick streaming vs non-streaming response format
        def respond(text, model=None):
            m = model or request_model
            if is_stream:
                return build_stream_response(text, m)
            return build_response(text, m)

        messages = body.get("messages", [])
        if not messages:
            return respond("No messages received.")

        user_message = messages[-1].get("content", "")
        user_query = str(user_message).strip()
        print("USER QUERY:", user_query)

        answer = ""
        confidence_score = 0.0
        grounding_status = "Potential Hallucination"
        sentence_analysis = []

        # 1. Search DB & Format Prompt
        results = collection.query(
            query_texts=[user_query],
            n_results=3
        )
        print("RAW RESULTS:", results)

        documents = []
        if results and "documents" in results:
            if results["documents"] and len(results["documents"]) > 0:
                documents = results["documents"][0]

        documents = [doc for doc in documents if isinstance(doc, str) and doc.strip()]

        if not documents:
            print("ERROR: No documents retrieved")
        else:
            print("SUCCESS: Retrieved", len(documents), "documents")

        context_str = ""
        if documents:
            for i in range(len(documents)):
                doc = documents[i]
                meta = results['metadatas'][0][i]
                context_str += f"\n[{meta['reference']}]\n{meta['shloka']}\nMeaning & Purport: {doc}\n"

        if not documents:
            return respond("No relevant verses found. Try rephrasing your query.")

        # 2. Get Answer from Groq
        formatted_prompt = prompt_template.format(
            context=context_str,
            question=user_query,
            username="Friend"
        )
        print("STEP: Generating answer")

        if documents:
            try:
                print("CALLING GROQ MODEL")
                answer = generate_response(formatted_prompt)
                print("GROQ SUCCESS")

                if not answer or "disturbance" in answer.lower():
                    return respond("Error generating response. Please try again.")

                # 3. Run verification using new dict-returning API
                print("STEP: Running verification")
                try:
                    verification = compute_grounding_score(answer, documents)
                    confidence_score = round(verification["confidence_score"], 2)
                    grounding_status = verification["grounding_status"]
                    sentence_analysis = verification["sentence_analysis"]
                    print("VERIFICATION RESULT:", grounding_status, confidence_score)

                    # --- Detailed terminal logging for developers ---
                    print("\n" + "=" * 60)
                    print("📊 GROUNDEDNESS VERIFICATION REPORT")
                    print("=" * 60)
                    print(f"  Status : {grounding_status}")
                    print(f"  Score  : {confidence_score}")
                    print("-" * 60)
                    if sentence_analysis:
                        for i, chunk_info in enumerate(sentence_analysis, 1):
                            label = chunk_info.get("label", "N/A")
                            score = chunk_info.get("score", 0)
                            ctype = chunk_info.get("type", "unknown")
                            text_preview = chunk_info.get("chunk", "")[:80]
                            icon = "✅" if label == "Grounded" else ("⚠️" if label == "Weakly Grounded" else "❌")
                            print(f"  {icon} Chunk {i} [{ctype}] → {label} ({score})")
                            print(f"     \"{text_preview}...\"")
                    else:
                        print("  (No scoreable chunks found)")
                    print("=" * 60 + "\n")

                except Exception as e:
                    print("VERIFICATION ERROR:", str(e))
                    confidence_score = 0.0
                    grounding_status = "Unknown"
                    sentence_analysis = []

            except RateLimitError:
                print("⚠️ Groq Rate Limit Hit!")
                return respond(
                    "Namaste, BhagvadGPT is currently experiencing a high volume of requests. Please take a moment to meditate and try again shortly."
                )
            except Exception as e:
                print("GROQ ERROR:", str(e))
                return respond("Model error. Try again.")
        else:
            return respond("Model error. Try again.")

        # --- Append brief groundedness summary to the response for the user ---
        status_icon = "✅" if grounding_status == "Grounded" else ("⚠️" if grounding_status in ("Partially Grounded", "Weakly Grounded") else ("❓" if grounding_status == "Unknown" else "❌"))
        answer += f"\n\n---\n📊 **Groundedness:** {status_icon} {grounding_status} | Confidence: {confidence_score}"

        print("FINAL ANSWER:", answer)
        return respond(answer)

    except Exception as e:
        print("❌ ERROR:", str(e))
        if body and body.get("stream", False):
            return build_stream_response(f"Internal error: {str(e)}", "bhagvadgpt")
        return build_response(f"Internal error: {str(e)}", "bhagvadgpt")


@app.get("/v1/models")
def list_models():
    return {
        "object": "list",
        "data": [
            {
                "id": "bhagvadgpt",
                "object": "model",
                "owned_by": "local"
            }
        ]
    }

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)