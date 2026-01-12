# Tableau Desktop Integration Guide

## 🎯 Overview
Your Financial Crime Detection system is now fully integrated with Tableau Desktop! Real-time fraud detection data is automatically exported to Tableau's data sources directory.

## 📁 Data Files Available

### 1. **fraud_transactions_enhanced.csv**
- **Purpose**: Detailed transaction data for fraud analysis
- **Key Fields**:
  - `TransactionID`: Unique identifier
  - `SourceAccount`/`TargetAccount`: Transaction parties
  - `Amount`: Transaction amount
  - `RiskScore`: Fraud risk score (0-100)
  - `IsFraud`: Fraud flag
  - `RiskLevel`: LOW/MEDIUM/HIGH
  - `HourOfDay`/`DayOfWeek`/`Month`: Time patterns
  - `TransactionType`: TRANSFER/PAYMENT

### 2. **fraud_accounts_enhanced.csv**
- **Purpose**: Account-level fraud analysis
- **Key Fields**:
  - `AccountID`: Unique account identifier
  - `AccountType`: Personal/Business
  - `Balance`: Account balance
  - `RiskScore`: Account risk score
  - `IsMuleAccount`: Money mule flag
  - `IsCommandCenter`: Command center flag
  - `Country`/`State`: Geographic data

### 3. **fraud_network.csv**
- **Purpose**: Network graph data for relationship analysis
- **Key Fields**:
  - `Source`/`Target`: Account connections
  - `Weight`: Transaction amounts
  - `TransactionCount`: Number of transactions
  - `RiskLevel`: Connection risk level

### 4. **fraud_summary.csv**
- **Purpose**: Executive dashboard metrics
- **Key Fields**:
  - `Metric`: KPI names
  - `Value`: Current values

## 🚀 Quick Start with Tableau Desktop

### Step 1: Connect to Data
1. Open Tableau Desktop
2. Click **"Connect"** → **"To a File"** → **"Text file"**
3. Navigate to: `C:\Users\[Username]\Documents\My Tableau Repository\Datasources`
4. Select the CSV files

### Step 2: Create Visualizations

#### **Fraud Detection Dashboard**
1. **Fraud Rate Trend**:
   - Drag `Timestamp` to Columns
   - Drag `IsFraud` to Rows
   - Change to "Line Chart"
   - Add `RiskScore` as color

2. **Risk Score Distribution**:
   - Drag `RiskScore` to Columns
   - Drag `Number of Records` to Rows
   - Create histogram

3. **High-Risk Accounts**:
   - Filter `RiskLevel` to "HIGH"
   - Create bar chart of `AccountID` vs `TransactionCount`

#### **Network Analysis**
1. **Account Relationships**:
   - Use `fraud_network.csv`
   - Drag `Source` and `Target` to create network
   - Use `Weight` for line thickness
   - Color by `RiskLevel`

#### **Geographic Analysis**
1. **Fraud by Location**:
   - Drag `State` to view
   - Add `Amount` as size
   - Color by `RiskLevel`

### Step 3: Build Executive Dashboard
1. Create separate sheets for each visualization
2. Combine in dashboard layout
3. Add filters for date ranges and risk levels
4. Include summary metrics from `fraud_summary.csv`

## 🔄 Automatic Data Updates

### Method 1: Manual Update
```powershell
# Run this command to update Tableau data
python update_tableau_data.py
```

### Method 2: Automatic Updates
The system automatically updates data when you:
1. Run the API data processing endpoint
2. Process new transactions via the fraud detection API

### Method 3: Scheduled Updates
Create a Windows Task Scheduler job to run `update_tableau_data.py` hourly.

## 📊 Recommended Tableau Dashboards

### 1. **Executive Fraud Dashboard**
- Fraud rate trend (last 30 days)
- Total fraud losses
- High-risk account count
- Geographic hotspots

### 2. **Investigator Dashboard**
- Transaction details with risk scores
- Account relationship networks
- Suspicious pattern alerts
- Case management workflow

### 3. **Compliance Dashboard**
- Regulatory metrics
- SAR (Suspicious Activity Report) counts
- AML (Anti-Money Laundering) compliance
- Audit trail

## 🎨 Advanced Visualizations

### **Network Graph**
- Use `fraud_network.csv`
- Create circular layout
- Size nodes by transaction count
- Color by risk level
- Add filters for minimum transaction amounts

### **Time Series Analysis**
- Hourly fraud patterns
- Day-of-week trends
- Monthly seasonality
- Anomaly detection

### **Geographic Heat Map**
- State-level fraud distribution
- Transaction amount heat map
- Risk concentration areas

## 🔧 Troubleshooting

### **Data Not Updating**
1. Ensure your API server is running on port 5003
2. Check authentication is working
3. Verify Tableau data directory permissions

### **Connection Issues**
1. Refresh data source in Tableau Desktop
2. Check CSV file formats
3. Verify file paths are correct

### **Performance Issues**
1. Use data extracts instead of live connections
2. Filter data by date ranges
3. Aggregate high-volume data

## 📞 Support

For issues with:
- **API Integration**: Check server logs
- **Tableau Connections**: Verify file paths
- **Data Quality**: Review CSV formats

## 🎉 Success Metrics

Your Tableau Desktop integration is successful when:
- ✅ Data files appear in Tableau Repository
- ✅ Visualizations load without errors
- ✅ Data updates automatically
- ✅ Fraud patterns are clearly visible
- ✅ Dashboards provide actionable insights

---

**Your Financial Crime Detection system is now fully integrated with Tableau Desktop!** 🎯
