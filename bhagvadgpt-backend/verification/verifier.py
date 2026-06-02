_model = None

def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model

def _cosine_similarity(a, b):
    from sklearn.metrics.pairwise import cosine_similarity
    return cosine_similarity(a, b)


def analyze_chunks(answer: str) -> list[dict]:
    """
    Split response into typed chunks. No scoring here.

    Chunk detection is generous — we want to capture as many
    scoreable chunks as possible, not miss them due to strict matching.
    """
    raw_chunks = [c.strip() for c in answer.split("\n\n") if len(c.strip()) > 30]
    results = []

    for chunk in raw_chunks:
        chunk_lower = chunk.lower()

        # Boilerplate / intro lines — classify as "other" so they are never scored
        if (
            "namaste" in chunk_lower
            or "to your situation these shlokas" in chunk_lower
            or "best answers" in chunk_lower
            or "radhe radhe" in chunk_lower
        ):
            chunk_type = "other"

        # Sanskrit verse block: contains a BG reference marker
        elif "[bg" in chunk_lower or chunk_lower.startswith("bg "):
            chunk_type = "verse"

        # Translation block: starts with or contains **Translation:**
        elif "translation:" in chunk_lower or chunk_lower.startswith("**translation"):
            chunk_type = "translation"

        # Explanation block: the "How this connects" section or any
        # substantive paragraph that discusses meaning or application
        elif (
            "connects to your situation" in chunk_lower
            or "how this" in chunk_lower
            or "this verse" in chunk_lower
            or "this teaches" in chunk_lower
            or "this means" in chunk_lower
            or "the gita" in chunk_lower
            or "karma yoga" in chunk_lower
            or "arjuna" in chunk_lower
            or "detachment" in chunk_lower
            or "inner peace" in chunk_lower
            or "spiritual" in chunk_lower
            or "dharma" in chunk_lower
        ):
            chunk_type = "explanation"

        else:
            chunk_type = "other"

        results.append({"chunk": chunk, "type": chunk_type})

    return results


def _build_translation_context(documents: list) -> str:
    """
    Extract the most semantically rich English text from retrieved documents.

    Strategy: prefer Translation + Purport sections. Fall back to full doc text.
    The DB stores docs as: "Themes: ... Purport: ... Translation: ..."
    """
    translation_parts = []
    purport_parts = []

    for doc in documents:
        doc_str = str(doc)

        # Extract Translation section
        if "Translation:" in doc_str:
            for segment in doc_str.split("Translation:")[1:]:
                text = segment.split("Themes:")[0].split("Purport:")[0].strip()
                if text:
                    translation_parts.append(text)

        # Extract Purport section (very semantically rich)
        if "Purport:" in doc_str:
            for segment in doc_str.split("Purport:")[1:]:
                text = segment.split("Translation:")[0].split("Themes:")[0].strip()
                if text:
                    purport_parts.append(text)

    combined = " ".join(purport_parts + translation_parts).strip()

    # Fallback: use full document text
    if not combined:
        combined = " ".join(str(d) for d in documents)

    return combined


def compute_grounding_score(answer: str, context) -> dict:
    documents = context if isinstance(context, list) else [context]

    # Build the English reference context once
    translation_context = _build_translation_context(documents)
    # Full context as softer fallback
    full_context = " ".join(str(d) for d in documents)

    model = _get_model()
    context_emb = model.encode([translation_context])
    full_context_emb = model.encode([full_context])

    chunks = analyze_chunks(answer)

    weights = {"translation": 1.0, "explanation": 2.0, "verse": 1.5}
    sentence_analysis = []
    total_score = 0.0
    total_weight = 0.0

    for chunk in chunks:
        chunk_type = chunk["type"]

        if chunk_type not in weights:
            continue

        chunk_text = chunk["chunk"]

        if len(chunk_text) < 40:
            continue

        chunk_emb = model.encode([chunk_text])

        score_primary = float(_cosine_similarity(chunk_emb, context_emb)[0][0])
        score_secondary = float(_cosine_similarity(chunk_emb, full_context_emb)[0][0])

        # Take the better of the two — no artificial boosting
        score = max(score_primary, score_secondary)

        if score >= 0.50:
            label = "Grounded"
        elif score >= 0.35:
            label = "Weakly Grounded"
        else:
            label = "Possibly Hallucinated"

        sentence_analysis.append({
            "chunk": chunk_text[:120],
            "score": round(score, 2),
            "label": label,
            "type": chunk_type,
        })

        weight = weights[chunk_type]
        total_score += score * weight
        total_weight += weight

    confidence_score = round(total_score / total_weight, 3) if total_weight > 0 else 0.0

    total = len(sentence_analysis)
    if total == 0:
        grounding_status = "Possibly Hallucinated"
    else:
        grounded_count = sum(1 for s in sentence_analysis if s["label"] == "Grounded")
        weak_count = sum(1 for s in sentence_analysis if s["label"] == "Weakly Grounded")
        grounded_ratio = grounded_count / total
        grounded_or_weak_ratio = (grounded_count + weak_count) / total

        if grounded_ratio >= 0.5:
            grounding_status = "Grounded"
        elif grounded_or_weak_ratio >= 0.5:
            grounding_status = "Partially Grounded"
        else:
            grounding_status = "Possibly Hallucinated"

    return {
        "confidence_score": confidence_score,
        "grounding_status": grounding_status,
        "sentence_analysis": sentence_analysis,
    }