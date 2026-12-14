import json
from pathlib import Path
from typing import Any

import dns.exception
import dns.resolver
from email_validator import EmailNotValidError, validate_email

BASE_DIR = Path(__file__).resolve().parent
DATA_STORE_DIR = BASE_DIR / "Data-store"
INPUT_JSON_PATH = DATA_STORE_DIR / "scrape-email-data.json"
OUTPUT_JSON_PATH = DATA_STORE_DIR / "email-validation-check.json"

DNS_TIMEOUT = 5.0


def has_dns_mail_record(domain: str) -> bool:
    """Verify domain has MX records (or fallback A/AAAA records for mail delivery)."""
    clean_domain = domain.strip().lower().rstrip(".")
    if not clean_domain:
        return False

    resolver = dns.resolver.Resolver()
    resolver.lifetime = DNS_TIMEOUT
    resolver.timeout = DNS_TIMEOUT

    # 1. Primary check: MX records
    try:
        mx_answers = resolver.resolve(clean_domain, "MX")
        if len(mx_answers) > 0:
            return True
    except (
        dns.resolver.NoAnswer,
        dns.resolver.NXDOMAIN,
        dns.resolver.NoNameservers,
        dns.exception.DNSException,
    ):
        pass

    # 2. Fallback check: A / AAAA records
    for record_type in ("A", "AAAA"):
        try:
            answers = resolver.resolve(clean_domain, record_type)
            if len(answers) > 0:
                return True
        except dns.exception.DNSException:
            continue

    return False


def is_valid_email_and_dns(raw_email: Any) -> tuple[bool, str | None]:
    """
    Validate email syntax/deliverability via email-validator and verify DNS records via dnspython.
    Returns (is_valid, normalized_email_or_none).
    """
    if raw_email is None:
        return False, None

    email_str = str(raw_email).strip()
    if not email_str or email_str.lower() in {"none", "null", "invalid email"}:
        return False, None

    # Step 1: email-validator check (disable internal DNS check so dnspython handles DNS explicitly)
    try:
        validated = validate_email(email_str, check_deliverability=False)
        normalized_email = validated.normalized
        domain = validated.domain
    except EmailNotValidError:
        return False, None

    # Step 2: DNS check via dnspython
    if not has_dns_mail_record(domain):
        return False, None

    return True, normalized_email


def save_json(records: list[dict[str, Any]], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Write validated lead records to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def run_email_validation(
    input_path: Path = INPUT_JSON_PATH,
    output_path: Path = OUTPUT_JSON_PATH,
) -> list[dict[str, Any]]:
    """Process leads one by one from scrape-email-data.json and write email-validation-check.json."""
    if not input_path.exists():
        raise FileNotFoundError(f"Input JSON file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as f:
        leads: list[dict[str, Any]] = json.load(f)

    results: list[dict[str, Any]] = []

    for index, lead in enumerate(leads, start=1):
        updated_lead = dict(lead)
        current_email = lead.get("email")

        # If no email was scraped at all (None / null / blank), keep it None (null in JSON)
        if current_email is None or str(current_email).strip() == "":
            updated_lead["email"] = None
            status_label = "no_email (null)"
        else:
            is_valid, normalized_email = is_valid_email_and_dns(current_email)
            if is_valid and normalized_email:
                updated_lead["email"] = normalized_email
                status_label = f"valid ({normalized_email})"
            else:
                updated_lead["email"] = "invalid email"
                status_label = f"invalid -> 'invalid email' (was: {current_email})"

        results.append(updated_lead)
        save_json(results, output_path)

        print(f"[{index}/{len(leads)}] {lead.get('title', 'Unknown')} -> {status_label}")

    return results


if __name__ == "__main__":
    run_email_validation()