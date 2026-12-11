"""Local, read-only heuristic checks for the three website sources."""
import json
import re
from datetime import datetime
from config import BASE_DIR, API_KEY, MODEL
from tools import FILES, read_file

# Each check has a stable identity, so repair cannot hide a finding by moving lines.
RULES = (
    ('credentials', 'FAIL', r'(?i)\b(?:gsk_[\w-]{16,}|sk-[\w-]{16,}|AKIA[A-Z0-9]{16})\b|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?i:\b(?:api[_-]?key|password|client[_-]?secret|access[_-]?token)\s*[:=]\s*[\"\'][^\"\'\n]{8,}[\"\'])', 'Possible embedded credential; remove it and rotate if real.'),
    ('dynamic-code', 'FAIL', r'\b(?:eval|Function)\s*\(', 'Avoid dynamic code execution; use explicit functions.'),
    ('external-script', 'FAIL', r'(?is)<script\b[^>]*\bsrc\s*=\s*[\"\']?\s*(?:https?:)?//', 'External script violates the static-site policy.'),
    ('insecure-http', 'FAIL', r'(?i)\b(?:src|href|action)\s*=\s*[\"\']http://|\bfetch\s*\(\s*[\"\']http://', 'Use HTTPS or a local resource; inspect the destination.'),
    ('html-injection', 'REVIEW', r'\b(?:innerHTML|outerHTML)\s*=|\binsertAdjacentHTML\s*\(|\bdocument\.write\s*\(', 'Inspect HTML sinks for untrusted data; prefer textContent and DOM APIs.'),
    ('sensitive-storage', 'REVIEW', r'(?i)\b(?:localStorage|sessionStorage)\.setItem\s*\(\s*[\"\'][^\"\']*(?:password|secret|token|credential|api.?key)', 'Do not store sensitive credentials in browser storage.'),
    ('new-tab', 'REVIEW', r'(?is)<a\b(?=[^>]*target\s*=\s*[\"\']_blank[\"\'])(?![^>]*rel\s*=\s*[\"\'][^\"\']*noopener)[^>]*>', 'Review new-tab link isolation; add rel=noopener where appropriate.'),
)


def scan_sources(sources):
    tests = []
    for filename in FILES:
        source = sources.get(filename, '')
        for rule, severity, pattern, advice in RULES:
            matches = list(re.finditer(pattern, source))
            lines = sorted({source.count('\n', 0, m.start()) + 1 for m in matches})
            tests.append({'test': f'security:{filename}:{rule}', 'status': severity if matches else 'PASS', 'detail': advice if matches else 'Pattern not detected', 'count':len(matches), 'lines':lines[:20]})
    return {'tests':tests, 'ai_review':None, 'scope':'Heuristic static checks only; not a security certification.'}


def has_credentials(report):
    return any(t['test'].endswith(':credentials') and t['status']=='FAIL' for t in report['tests'])


def guard_sources(sources):
    if has_credentials(scan_sources(sources)):
        raise ValueError('Possible embedded credentials detected. Remove/redact locally before sending source to Groq; rotate real exposed credentials.')


def run_security(use_ai=True, sources=None):
    if sources is None:
        sources = {n:read_file(n) for n in FILES}
    report = scan_sources(sources)
    findings = [t for t in report['tests'] if t['status'] != 'PASS']
    for t in findings:
        print(f"[{t['status']}] {t['test']} lines={t['lines']}: {t['detail']}")
    print(f'[SECURITY] {len(findings)} findings; pattern checks only.')
    if use_ai and findings:
        try:
            from groq import Groq
            if not API_KEY: raise ValueError('Missing GROQ_API_KEY')
            response = Groq(api_key=API_KEY,timeout=60,max_retries=1).chat.completions.create(
                model=MODEL,reasoning_effort='low',max_completion_tokens=1000,
                messages=[{'role':'system','content':'You are a defensive security reviewer. Given only local scanner metadata, explain remediation and false positive limitations. Never claim exploitation or security certification. Do not request secret values.'},{'role':'user','content':json.dumps(findings)}])
            report['ai_review']=response.choices[0].message.content
            print('[AI SECURITY REVIEW]',report['ai_review'])
        except Exception as exc:
            report['ai_error']=type(exc).__name__
            print('[AI SECURITY REVIEW UNAVAILABLE]',report['ai_error'])
    root=BASE_DIR/'security_reports'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    root.mkdir(parents=True)
    (root/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('[SECURITY REPORT]',root/'report.json')
    return report


def combine_checks(sources, qa_runner, use_ai=True):
    security=run_security(use_ai=use_ai,sources=sources)
    if has_credentials(security):
        return {'tests':security['tests']+[{'test':'security:credential gate','status':'ERROR','detail':'Remove possible credentials locally before browser testing or AI repair.'}], 'security':security}
    qa=qa_runner(use_ai=use_ai,sources=sources)
    return {**qa,'tests':(qa.get('tests') or [{'test':'QA missing results','status':'ERROR','detail':'No browser results'}])+security['tests'],'security':security}
