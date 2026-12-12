"""Deterministic, dependency-free TF-IDF runbook retrieval for OpsPilot AI v2.

This module provides guidance only. It never executes or authorizes remediation.
"""
from __future__ import annotations
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

RUNBOOK_DIR = Path(__file__).resolve().parent / 'runbooks'
INCIDENT_RUNBOOKS = {'INC-001': 'RB-001', 'INC-002': 'RB-002', 'INC-003': 'RB-003'}
TOKEN_RE = re.compile(r'[a-z0-9]+')


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower().replace('_', ' '))


def load_sections(directory: Path = RUNBOOK_DIR) -> list[dict]:
    if not directory.is_dir():
        raise FileNotFoundError(f'Runbook directory not found: {directory}')
    sections = []
    for path in sorted(directory.glob('RB-*.md')):
        raw = path.read_text(encoding='utf-8')
        headings = re.split(r'(?m)^##\s+', raw)
        title = headings[0].splitlines()[0].lstrip('# ').strip()
        match = re.match(r'(RB-\d+)', path.name)
        if not match:
            continue
        runbook_id = match.group(1)
        incident_match = re.search(r'(?m)^- Incident:\s*(INC-\d+)', raw)
        incident_id = incident_match.group(1) if incident_match else None
        for part in headings[1:]:
            lines = part.splitlines()
            heading = lines[0].strip()
            body = '\n'.join(lines[1:]).strip()
            if body:
                sections.append({'runbook_id': runbook_id, 'incident_id': incident_id,
                                 'title': title, 'section': heading, 'text': body,
                                 'source': f'{path.name}#{heading.lower().replace(" ", "-")}'})
    if not sections:
        raise ValueError('No runbook sections found')
    return sections


class RunbookRetriever:
    def __init__(self, directory: Path = RUNBOOK_DIR):
        self.sections = load_sections(directory)
        self.tokens = [Counter(tokenize(x['section'] + ' ' + x['text'])) for x in self.sections]
        n = len(self.tokens)
        document_frequency = Counter()
        for counts in self.tokens:
            document_frequency.update(counts.keys())
        self.idf = {term: math.log((n + 1) / (df + 1)) + 1 for term, df in document_frequency.items()}
        self.vectors = [self._vector(counts) for counts in self.tokens]

    def _vector(self, counts):
        total = sum(counts.values()) or 1
        vector = {t: (c / total) * self.idf.get(t, 0) for t, c in counts.items()}
        norm = math.sqrt(sum(v*v for v in vector.values())) or 1
        return {t: v/norm for t, v in vector.items()}

    def retrieve(self, query: str, incident_id: str, top_k: int = 3) -> dict:
        incident_id = incident_id.upper().strip()
        expected = INCIDENT_RUNBOOKS.get(incident_id)
        if not expected:
            return {'status': 'UNSUPPORTED_INCIDENT', 'incident_id': incident_id, 'results': []}
        if not query or not query.strip():
            return {'status': 'INVALID_QUERY', 'incident_id': incident_id, 'results': []}
        query_counts = Counter(tokenize(query))
        query_vector = self._vector(query_counts)
        ranked = []
        for section, vector in zip(self.sections, self.vectors):
            if section['runbook_id'] != expected or section['incident_id'] != incident_id:
                continue
            score = sum(value * vector.get(term, 0) for term, value in query_vector.items())
            ranked.append((score, section))
        ranked.sort(key=lambda pair: (-pair[0], pair[1]['section']))
        matches = []
        for score, section in ranked[:max(1, min(int(top_k), 5))]:
            matches.append({**section, 'score': round(score, 4)})
        return {'status': 'OK' if matches else 'NO_MATCH', 'incident_id': incident_id,
                'runbook_id': expected, 'results': matches,
                'notice': 'Synthetic guidance only; approval and execution remain backend-enforced.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--incident', required=True)
    parser.add_argument('--query', required=True)
    parser.add_argument('--top-k', type=int, default=3)
    args = parser.parse_args()
    print(json.dumps(RunbookRetriever().retrieve(args.query, args.incident, args.top_k), indent=2))


if __name__ == '__main__':
    main()
