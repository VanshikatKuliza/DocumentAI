# Google Cloud Document AI Configuration
import os
from dotenv import load_dotenv

load_dotenv()

# Set credentials if provided
if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

PROJECT_ID = os.getenv("PROJECT_ID")
LOCATION = os.getenv("LOCATION", "us")

# Classifier Processor
CLASSIFIER_PROCESSOR_ID = os.getenv("CLASSIFIER_PROCESSOR_ID")

# Custom Extractor Processor IDs
AADHAAR_EXTRACTOR_ID = os.getenv("AADHAAR_EXTRACTOR_ID")
PAN_EXTRACTOR_ID = os.getenv("PAN_EXTRACTOR_ID")
ELECTRICITY_BILL_EXTRACTOR_ID = os.getenv("ELECTRICITY_BILL_EXTRACTOR_ID")
CIBIL_INDIV_EXTRACTOR_ID = os.getenv("CIBIL_INDIV_EXTRACTOR_ID")
CIBIL_COMPANY_EXTRACTOR_ID = os.getenv("CIBIL_COMPANY_EXTRACTOR_ID")
PASSPORT_EXTRACTOR_ID = os.getenv("PASSPORT_EXTRACTOR_ID")
UDYAM_EXTRACTOR_ID = os.getenv("UDYAM_EXTRACTOR_ID")
VOTER_EXTRACTOR_ID = os.getenv("VOTER_EXTRACTOR_ID")
SALE_DEED_EXTRACTOR_ID = os.getenv("SALE_DEED_EXTRACTOR_ID")

# Prebuilt Processor IDs
BANK_PREBUILT_ID = os.getenv("BANK_PREBUILT_ID")
GST_PREBUILT_ID = os.getenv("GST_PREBUILT_ID")

# Document type mapping
DOCUMENT_TYPES = [
    "aadhaar",
    "bank_statement",
    "cibil_company",
    "cibil_individual",
    "electricity_bill",
    "gst_certificate",
    "pan",
    "passport",
    "udyam",
    "voter_id",
    "sale_deed"
]
