import config


def route_to_extractor(document_type):
    """
    Route document type to appropriate processor ID.
    Returns processor ID string.
    """
    routing_map = {
        # Actual classifier output names (from your custom classifier)
        "AadharCard-front": config.AADHAAR_EXTRACTOR_ID,
        "AadharCard-back": config.AADHAAR_BACK_EXTRACTOR_ID,
        "aadharcard-back": config.AADHAAR_BACK_EXTRACTOR_ID,  # lowercase variant
        "Pan-Card": config.PAN_EXTRACTOR_ID,
        "Electricity_Bill": config.ELECTRICITY_BILL_EXTRACTOR_ID,
        "Cibil": config.CIBIL_INDIV_EXTRACTOR_ID,
        "cibil-individual": config.CIBIL_INDIV_EXTRACTOR_ID,
        "cibil-company": config.CIBIL_COMPANY_EXTRACTOR_ID,
        "Passport": config.PASSPORT_EXTRACTOR_ID,
        "Udyam": config.UDYAM_EXTRACTOR_ID,
        "Voter_ID": config.VOTER_EXTRACTOR_ID,
        "Sale-Deed": config.SALE_DEED_EXTRACTOR_ID,
        "Bank_Statement": config.BANK_PREBUILT_ID,
        "GST_Certificate": config.GST_PREBUILT_ID,
        "GSTR_3B": config.GSTR3B_EXTRACTOR_ID,
        "GSTR-3B": config.GSTR3B_EXTRACTOR_ID,
        "GSTR3B": config.GSTR3B_EXTRACTOR_ID,  # variants
        "Financial_Statement": config.FINANCIAL_STATEMENT_SPLITTER_ID,
        "Financial-Statement": config.FINANCIAL_STATEMENT_SPLITTER_ID,
        "FinancialStatement": config.FINANCIAL_STATEMENT_SPLITTER_ID,
        "ITR6": config.ITR6_EXTRACTOR_ID,
        "ITR-6": config.ITR6_EXTRACTOR_ID,
        "itr6": config.ITR6_EXTRACTOR_ID,
        "ITR_6": config.ITR6_EXTRACTOR_ID,
        "itr_6": config.ITR6_EXTRACTOR_ID,
        "ITR": config.ITR6_EXTRACTOR_ID,
        "itr": config.ITR6_EXTRACTOR_ID,
        "Certificate_of_Incorporation": config.COI_EXTRACTOR_ID,
        "Certificate_of_incorporation": config.COI_EXTRACTOR_ID,  # lowercase variant
        "Certificate-of-Incorporation": config.COI_EXTRACTOR_ID,
        "Certificate-of-incorporation": config.COI_EXTRACTOR_ID,
        "COI": config.COI_EXTRACTOR_ID,
        "coi": config.COI_EXTRACTOR_ID,
        "Applicant_Photo": config.APPLICANT_PHOTO_EXTRACTOR_ID,
        "Applicant_photo": config.APPLICANT_PHOTO_EXTRACTOR_ID,
        "applicant_photo": config.APPLICANT_PHOTO_EXTRACTOR_ID,
        "ApplicantPhoto": config.APPLICANT_PHOTO_EXTRACTOR_ID,
        "applicant-photo": config.APPLICANT_PHOTO_EXTRACTOR_ID,
        "Application_Form": config.APPLICATION_FORM_EXTRACTOR_ID,
        "Application_form": config.APPLICATION_FORM_EXTRACTOR_ID,
        "application_form": config.APPLICATION_FORM_EXTRACTOR_ID,
        "ApplicationForm": config.APPLICATION_FORM_EXTRACTOR_ID,
        "application-form": config.APPLICATION_FORM_EXTRACTOR_ID,
        "GST_F5": config.GST_F5_EXTRACTOR_ID,
        "GST-F5": config.GST_F5_EXTRACTOR_ID,
        "gst_f5": config.GST_F5_EXTRACTOR_ID,
        "gst-f5": config.GST_F5_EXTRACTOR_ID,
        "GSTF5": config.GST_F5_EXTRACTOR_ID,
    }
    
    processor_id = routing_map.get(document_type)
    
    if processor_id:
        print(f"Routed {document_type} to processor: {processor_id}")
    else:
        print(f"No processor found for document type: {document_type}")
    
    return processor_id
