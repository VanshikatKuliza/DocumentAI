import config


def route_to_extractor(document_type):
    """
    Route document type to appropriate processor ID.
    Returns processor ID string.
    """
    routing_map = {
        # Actual classifier output names (from your custom classifier)
        "AadharCard-front": config.AADHAAR_EXTRACTOR_ID,
        "AadharCard-back": config.AADHAAR_EXTRACTOR_ID,
        "Pan-Card": config.PAN_EXTRACTOR_ID,
        "Electricity_Bill": config.ELECTRICITY_BILL_EXTRACTOR_ID,
        "Cibil": config.CIBIL_INDIV_EXTRACTOR_ID,
        "Passport": config.PASSPORT_EXTRACTOR_ID,
        "Udyam": config.UDYAM_EXTRACTOR_ID,
        "Voter_ID": config.VOTER_EXTRACTOR_ID,
        "Sale-Deed": config.SALE_DEED_EXTRACTOR_ID,
        "Bank_Statement": config.BANK_PREBUILT_ID,
        "GST_Certificate": config.GST_PREBUILT_ID,
    }
    
    processor_id = routing_map.get(document_type)
    
    if processor_id:
        print(f"Routed {document_type} to processor: {processor_id}")
    else:
        print(f"No processor found for document type: {document_type}")
    
    return processor_id
