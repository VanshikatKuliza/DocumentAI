#!/bin/bash

# Deployment script for GCP Cloud Run
# Make executable: chmod +x deploy.sh
# Run: ./deploy.sh

set -e  # Exit on error

echo "🚀 Deploying Document Processing API to GCP Cloud Run..."
echo ""

# Configuration
PROJECT_ID="stone-cathode-480110-i0"
SERVICE_NAME="document-processor"
REGION="europe-west1"  # EU region since your LOCATION=eu
LOCATION="eu"

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    echo "❌ gcloud CLI not found. Please install it first:"
    echo "   https://cloud.google.com/sdk/docs/install"
    exit 1
fi

# Set project
echo "📋 Setting GCP project to: $PROJECT_ID"
gcloud config set project $PROJECT_ID

# Enable required APIs
echo "🔧 Enabling required APIs..."
gcloud services enable cloudbuild.googleapis.com
gcloud services enable run.googleapis.com
gcloud services enable documentai.googleapis.com

# Deploy to Cloud Run
echo "📦 Building and deploying to Cloud Run..."
gcloud run deploy $SERVICE_NAME \
  --source . \
  --platform managed \
  --region $REGION \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 1 \
  --timeout 300 \
  --max-instances 10 \
  --set-env-vars PROJECT_ID=$PROJECT_ID \
  --set-env-vars LOCATION=$LOCATION \
  --set-env-vars CLASSIFIER_PROCESSOR_ID=c8fa297bd743b8b3 \
  --set-env-vars AADHAAR_EXTRACTOR_ID=cadbae1ba5dda18b \
  --set-env-vars AADHAAR_BACK_EXTRACTOR_ID=e450a2efb8bb08c9 \
  --set-env-vars PAN_EXTRACTOR_ID=e980408a745d49c8 \
  --set-env-vars ELECTRICITY_BILL_EXTRACTOR_ID=77a00ab2edde8045 \
  --set-env-vars PASSPORT_EXTRACTOR_ID=4dbe0a058b7454b \
  --set-env-vars UDYAM_EXTRACTOR_ID=45c96ec344371e2f \
  --set-env-vars VOTER_EXTRACTOR_ID=e980408a745d49c8 \
  --set-env-vars SALE_DEED_EXTRACTOR_ID=5824c1f411c661e2 \
  --set-env-vars CIBIL_INDIV_EXTRACTOR_ID=759993bd7a688f4e \
  --set-env-vars CIBIL_COMPANY_EXTRACTOR_ID=759993bd7a688f4e \
  --set-env-vars BANK_PREBUILT_ID=99e07f432be40fcc \
  --set-env-vars GST_PREBUILT_ID=e2007b5a0a307d49 \
  --set-env-vars GSTR3B_EXTRACTOR_ID=28909f2959b60060 \
  --set-env-vars FINANCIAL_STATEMENT_SPLITTER_ID=5ab36eda11c9f6f9 \
  --set-env-vars BALANCE_SHEET_EXTRACTOR_ID=c48210bc51cdcd5 \
  --set-env-vars CASH_FLOW_EXTRACTOR_ID=d75ac2069644edaa \
  --set-env-vars PROFIT_LOSS_EXTRACTOR_ID=29b72de933f6a5ca \
  --set-env-vars ITR6_EXTRACTOR_ID=9acfbcb778cb3376 \
  --set-env-vars COI_EXTRACTOR_ID=11a3d96802d333a6 \
  --set-env-vars APPLICATION_FORM_EXTRACTOR_ID=a62e6951830939c2 \
  --set-env-vars GST_F5_EXTRACTOR_ID=a9516068676172ff

echo ""
echo "✅ Deployment complete!"
echo ""
echo "🌐 Your API is now live at:"
gcloud run services describe $SERVICE_NAME --region $REGION --format 'value(status.url)'
echo ""
echo "📝 Test it with:"
echo "   curl \$(gcloud run services describe $SERVICE_NAME --region $REGION --format 'value(status.url)')/health"
