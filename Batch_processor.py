
import os
import json
import re
import requests

from dotenv import load_dotenv
from openai import OpenAI

# STEP 1: Load environment variables
load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
SHEETDB_API_URL = os.getenv("SHEETDB_API_URL")

if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY is missing")

if not SHEETDB_API_URL:
    raise ValueError("SHEETDB_API_URL is missing")

# STEP 2: Connect to OpenRouter
client = OpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1"
)

# STEP 3: Multiple resume inputs
batch_resumes = [
    """
    name: Srikanth
    email: Srikanth@gmail.com
    role: Python Developer
    """,

    """
    name: Avinash
    email: AvinashPaul@gmail.com
    role: Java Developer
    """,

    """
    name: Sanjay
    email: Sanjay@gmail.com
    role: Prompt Engineering
    """,

    """
    name: Shravan
    email: Shravan@gmail.com
    role: Software Developer
    """
]


# STEP 4: Email validation
def validate_email(email):

    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    return bool(re.fullmatch(pattern, email))


# STEP 5: Candidate validation
def validate_candidate(candidate):

    if not isinstance(candidate, dict):
        return False, "Invalid candidate format"

    name = candidate.get("name", "")
    email = candidate.get("email", "")
    role = candidate.get("role", "")

    if not isinstance(name, str) or len(name.strip()) < 2:
        return False, "Name is missing or invalid"

    if not isinstance(email, str) or not email.strip():
        return False, "Email is missing"

    if not isinstance(role, str) or not role.strip():
        return False, "Role is missing"

    if not validate_email(email.strip()):
        return False, "Invalid email ID"

    return True, "Valid record"


# STEP 6: Extract candidate information using LLM
def extract_candidate(profile_text):

    response = client.chat.completions.create(
        model="openrouter/free",
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": """
                You are a resume extraction assistant.
                Extract candidate information.
                Return only valid JSON with these lowercase keys:
                name, email, role.
                """
            },
            {
                "role": "user",
                "content": profile_text
            }
        ]
    )

    result = response.choices[0].message.content

    if not result:
        raise ValueError("LLM returned an empty response")

    return json.loads(result)


# STEP 7: Process multiple candidates
def process_candidate(profile_list):

    bulk_data = []

    print("\nStarting candidate processing...\n")

    for index, profile in enumerate(profile_list):

        try:
            candidate = extract_candidate(profile)

            is_valid, reason = validate_candidate(candidate)

            if is_valid:

                candidate["name"] = candidate["name"].strip()
                candidate["email"] = candidate["email"].strip()
                candidate["role"] = candidate["role"].strip()

                candidate["status"] = "verified"

                bulk_data.append(candidate)

                print(
                    f"[PASS] Candidate {index}: "
                    f"{candidate['name']}"
                )

            else:
                print(f"[DROP] Candidate {index}: {reason}")

        except (json.JSONDecodeError, TypeError, KeyError) as error:

            print(
                f"[DROP] Candidate {index}: "
                f"Extraction error - {error}"
            )

        except Exception as error:

            print(f"[DROP] Candidate {index}: {error}")

    return bulk_data


# STEP 8: Upload valid candidates to SheetDB


def push_bulk_to_sheet(bulk_data):

    if not bulk_data:
        print("No valid records available for upload.")
        return

    if not isinstance(bulk_data, list):
        print("Error: bulk_data must be a list")
        return

    for record in bulk_data:
        if not isinstance(record, dict):
            print("Error: Each candidate must be a dictionary")
            return

    payload = {"data": bulk_data}

    print("\nSending data to SheetDB...")
    print("Payload:")
    print(json.dumps(payload, indent=4))

    try:
        response = requests.post(
            SHEETDB_API_URL,
            json=payload,
            timeout=30
        )

        print("\nHTTP Status:", response.status_code)
        print("SheetDB Response:", response.text)

        response.raise_for_status()

        print("\nBulk upload successful!")
        print("Uploaded records:", len(bulk_data))

    except requests.RequestException as error:
        print("\nSheetDB upload failed:", error)


# STEP 9: Main execution
if __name__ == "__main__":

    validate_candidates = process_candidate(batch_resumes)

    push_bulk_to_sheet(validate_candidates)
