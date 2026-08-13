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
AADHAAR_BACK_EXTRACTOR_ID = os.getenv("AADHAAR_BACK_EXTRACTOR_ID")
PAN_EXTRACTOR_ID = os.getenv("PAN_EXTRACTOR_ID")
ELECTRICITY_BILL_EXTRACTOR_ID = os.getenv("ELECTRICITY_BILL_EXTRACTOR_ID")
CIBIL_INDIV_EXTRACTOR_ID = os.getenv("CIBIL_INDIV_EXTRACTOR_ID")
CIBIL_COMPANY_EXTRACTOR_ID = os.getenv("CIBIL_COMPANY_EXTRACTOR_ID")
PASSPORT_EXTRACTOR_ID = os.getenv("PASSPORT_EXTRACTOR_ID")
UDYAM_EXTRACTOR_ID = os.getenv("UDYAM_EXTRACTOR_ID")
VOTER_EXTRACTOR_ID = os.getenv("VOTER_EXTRACTOR_ID")
SALE_DEED_EXTRACTOR_ID = os.getenv("SALE_DEED_EXTRACTOR_ID")
APPLICATION_FORM_EXTRACTOR_ID = os.getenv("APPLICATION_FORM_EXTRACTOR_ID")
GST_F5_EXTRACTOR_ID = os.getenv("GST_F5_EXTRACTOR_ID")

# Prebuilt Processor IDs
BANK_PREBUILT_ID = os.getenv("BANK_PREBUILT_ID")
GST_PREBUILT_ID = os.getenv("GST_PREBUILT_ID")
GSTR3B_EXTRACTOR_ID = os.getenv("GSTR3B_EXTRACTOR_ID")

# Financial Statement Processors
FINANCIAL_STATEMENT_SPLITTER_ID = os.getenv("FINANCIAL_STATEMENT_SPLITTER_ID")
BALANCE_SHEET_EXTRACTOR_ID = os.getenv("BALANCE_SHEET_EXTRACTOR_ID")
CASH_FLOW_EXTRACTOR_ID = os.getenv("CASH_FLOW_EXTRACTOR_ID")
PROFIT_LOSS_EXTRACTOR_ID = os.getenv("PROFIT_LOSS_EXTRACTOR_ID")
ITR6_EXTRACTOR_ID = os.getenv("ITR6_EXTRACTOR_ID")

# GCS Staging (for URL-based pipeline endpoints)
GCS_STAGING_BUCKET = os.getenv("GCS_STAGING_BUCKET", f"{os.getenv('PROJECT_ID', '')}-document-ai-staging")
GCS_STAGING_PREFIX = os.getenv("GCS_STAGING_PREFIX", "document-ai-staging")
DELETE_AFTER_PROCESS = os.getenv("DELETE_AFTER_PROCESS", "false").lower() == "true"

# Certificate of Incorporation
COI_EXTRACTOR_ID = os.getenv("COI_EXTRACTOR_ID")

# Applicant Photo
APPLICANT_PHOTO_EXTRACTOR_ID = os.getenv("APPLICANT_PHOTO_EXTRACTOR_ID", "1eaa81d0851eebd0")

# Document type mapping
DOCUMENT_TYPES = [
    "aadhaar",
    "aadhar_back",
    "bank_statement",
    "cibil_company",
    "cibil_individual",
    "electricity_bill",
    "gst_certificate",
    "gstr3b",
    "pan",
    "passport",
    "udyam",
    "voter_id",
    "sale_deed",
    "financial_statement",
    "itr6",
    "certificate_of_incorporation",
    "applicant_photo",
    "application_form",
    "gst_f5"
]
