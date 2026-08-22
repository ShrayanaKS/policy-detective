import re
from urllib.parse import urlparse
from typing import List, Set


class QuestionCategorizer:
    """Categorizes policy questions deterministically based on domain terms and keywords."""

    CATEGORIES = {
        "refund": {"refund", "refunds", "money back", "reimbursement", "return"},
        "cancellation": {"cancel", "cancellation", "cancelling", "terminate", "termination", "reschedule"},
        "terms": {"terms", "conditions", "terms of service", "tos", "agreement"},
        "privacy": {"privacy", "data", "cookies", "tracking", "gdpr", "personal information"},
        "eligibility": {"eligible", "eligibility", "qualify", "requirements", "criteria", "student", "age"},
        "fees": {"fee", "fees", "cost", "charge", "pricing", "penalty"},
        "documentation": {"example", "documentation", "permission", "domain", "rfc", "iana"},
        "rules": {"rule", "rules", "guidelines", "policy", "code of conduct"}
    }

    @classmethod
    def extract_domain(cls, url: str) -> str:
        """Extract clean domain name from URL."""
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc or "unknown_domain"

    @classmethod
    def categorize(cls, question: str) -> str:
        """Map user question to a primary question category."""
        lower_q = question.lower()
        words = set(re.findall(r'\w+', lower_q))

        best_category = "general"
        max_overlap = 0

        for cat, keywords in cls.CATEGORIES.items():
            overlap = len(words.intersection(keywords))
            # Also check substring match for multi-word phrases
            for kw in keywords:
                if " " in kw and kw in lower_q:
                    overlap += 2
            if overlap > max_overlap:
                max_overlap = overlap
                best_category = cat

        return best_category

    @classmethod
    def extract_keywords(cls, question: str) -> List[str]:
        """Extract key inquiry terms from question."""
        lower_q = question.lower()
        words = re.findall(r'\w+', lower_q)
        stopwords = {"the", "a", "an", "is", "can", "i", "what", "how", "where", "this", "on", "for", "in", "to", "and", "or", "of", "with", "without", "you", "my", "we", "be", "do"}
        return [w for w in words if len(w) > 2 and w not in stopwords][:6]
