from langchain_core.language_models import LLM
from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from typing import Optional, List, Any
import re


class MockLLM(LLM):
    """Context-aware mock LLM: extracts concise answers from the provided contract text."""

    @property
    def _llm_type(self) -> str:
        return "mock"

    def _call(self, prompt: str, stop: Optional[List[str]] = None, run_manager: Optional[CallbackManagerForLLMRun] = None, **kwargs: Any) -> str:
        text = prompt or ""

        # Extract question (single-line) and contract context (after 'Contract text:')
        q_match = re.search(r"Question:\s*(.*?)(?:\n|$)", text, flags=re.IGNORECASE)
        question = q_match.group(1).strip() if q_match else ""

        c_match = re.search(r"Contract text:\s*(.*)", text, flags=re.IGNORECASE | re.DOTALL)
        context = c_match.group(1).strip() if c_match else text

        # Debug: log extracted values
        import sys
        print(f"[MockLLM DEBUG] Question: '{question}'", file=sys.stderr)
        print(f"[MockLLM DEBUG] Context preview: '{context[:150]}'", file=sys.stderr)

        q_lower = question.lower()
        ctx = context

        # Helper: return first matching regex group or full match
        def extract(pat, flags=0):
            m = re.search(pat, ctx, flags)
            if not m:
                return None
            # prefer capture groups
            if m.groups():
                for g in m.groups():
                    if g and g.strip():
                        return g.strip()
            return m.group(0).strip()

        # Patterns for fields
        insurer_pat = r"assureur\s*[:\-]?\s*(.+)|compagnie d'assurance\s*[:\-]?\s*(.+)"
        insured_pat = r"assur[eé]\s*[:\-]?\s*(.+)"
        deductible_pat = r"([^.\n]*franch[iî]s[e]?[^.\n]*[\d\s,\.]*€[^.\n]*)"
        euro_pat = r"([^.\n]*\d+[\d\s,\.]*€[^.\n]*)"
        coverage_sentence_re = r"[^.\n]*\b(couvert|couverture|garanti|garanties|cover|coverage|covers|insured for)\b[^.\n]*"

        # If question explicitly asks about insurer
        if re.search(r"insur|assureur|who is the insurer|compagnie", q_lower):
            out = extract(insurer_pat, re.IGNORECASE)
            if out:
                return out
            return "Not found in contract. Please check the contract or upload a different version."

        # If question asks about insured
        if re.search(r"insured|assur|who is the insured", q_lower):
            out = extract(insured_pat, re.IGNORECASE)
            if out:
                return out
            return "Not found in contract. Please check the contract or upload a different version."

        # If question asks about deductible/franchise
        if re.search(r"deductible|franchise|franchis", q_lower):
            out = extract(deductible_pat, re.IGNORECASE)
            if out:
                return out
            out = extract(euro_pat)
            if out:
                return out
            return "Not found in contract. Please check the contract or upload a different version."

        # If question asks about coverage, try to return sentences mentioning coverage/garanties/couvert
        if re.search(r"coverage|cover|what is covered|what coverage|couvert|couverture|garantie|garanties", q_lower):
            hits = re.findall(coverage_sentence_re, ctx, flags=re.IGNORECASE)
            if hits:
                # re.findall returns capture groups; findall of full pattern with no groups better—use split instead
                sentences = re.split(r"(?<=[\.\n])\s+", ctx)
                coverage_sents = [s.strip() for s in sentences if re.search(r"\b(couvert|couverture|garanti|garanties|cover|coverage|covers|insured for)\b", s, flags=re.IGNORECASE)]
                if coverage_sents:
                    # join up to two sentences to keep concise
                    return " ".join(coverage_sents[:2])
            # fallback: return a short preview of the context (first non-empty line)
            for line in ctx.splitlines():
                if line.strip():
                    return line.strip()[:400]
            return "Not found in contract. Please check the contract or upload a different version."

        # Generic fallback: try to return a short context preview (avoid returning unrelated franchise amounts)
        for line in ctx.splitlines():
            if line.strip():
                return line.strip()[:400]

        return "This is a mock response. The LLM is not available."


# expose the mock LLM used by agents
llm = MockLLM()
