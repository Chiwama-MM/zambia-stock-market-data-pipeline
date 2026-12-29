import requests
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np 
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
import pdfplumber
import os
import time
import boto3
import s3fs



# Extract the Exchange Rate from the Bank of Zambia website
# ✅ Set up Selenium WebDriver
options = webdriver.ChromeOptions()
options.add_argument("--headless")  # Run without opening a browser

service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

# ✅ Define the URL for scraping
url = 'https://www.boz.zm/index.htm'
driver.get(url)

# ✅ Wait for JavaScript to load (adjust time if needed)
time.sleep(5)

# ✅ Extract the exchange rate date using the XPath
try:
    exchange_rate_date = driver.find_element(By.XPATH, "/html/body/main/div[2]/section/div/div/div[2]/div/div[1]/div/div/table/thead/tr[1]/th/span").text
    print(f"📅 Extracted Exchange Rate Date: {exchange_rate_date}")
except Exception as e:
    print("⚠️ Exchange Rate Date not found:", str(e))
    exchange_rate_date = None

# ✅ Locate the exchange rate table
try:
    exchange_table = driver.find_element(By.ID, "hp_usd")  # Ensure the correct table is selected

    # ✅ Extract all rows from the table
    rows = exchange_table.find_elements(By.TAG_NAME, "tr")[2:]  # Skip headers

    # ✅ Create an empty DataFrame
    DailyUSDRate = pd.DataFrame(columns=['Date', 'Time', 'Buying', 'Selling'])

    for row in rows:
        cols = row.find_elements(By.TAG_NAME, "td")
        if len(cols) == 3:  # Ensure it's a valid data row
            time_value = cols[0].text.strip()
            buying_rate = cols[1].text.strip()
            selling_rate = cols[2].text.strip()

            # ✅ Append extracted data to the DataFrame
            DailyUSDRate = pd.concat([DailyUSDRate, pd.DataFrame({'Date': [exchange_rate_date],
                                                                  'Time': [time_value],
                                                                  'Buying': [buying_rate],
                                                                  'Selling': [selling_rate]})], ignore_index=True)

    # ✅ Print the full DataFrame
    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_colwidth', None)

    # ✅ Change the DataFrame index to start at 1
    DailyUSDRate.index += 1

    print("\n📊 Extracted Exchange Rates:")
    print(DailyUSDRate)

except Exception as e:
    print("⚠️ Exchange rate table not found or could not be extracted:", str(e))

# ✅ Close the Selenium browser
driver.quit()

# Copy the extracted data to a new DataFrame for transformation

dim_exchange_rate = DailyUSDRate.copy()

# Convert Buying and Selling columns to numeric values
dim_exchange_rate['Buying'] = pd.to_numeric(dim_exchange_rate['Buying'], errors='coerce')
dim_exchange_rate['Selling'] = pd.to_numeric(dim_exchange_rate['Selling'], errors='coerce')

# Create csv file for export to S3



#Extract the Lusaka Stock Exchange data

# Create URL for scraping
url = 'https://www.luse.co.zm/market-data/'

# Load web page HTML
r = requests.get(url)

# Check if the request was successful
if r.status_code == 200:
    print(f"Successfully fetched data from {url}")
    # Get HTML content
    html_data = r.content

    # Parse the HTML content using BeautifulSoup
    soup = BeautifulSoup(html_data, 'html.parser')

    # Find all tables on the page
    tables = soup.find_all('table')

    # Check if any tables were found
    if tables:
        print(f"Found {len(tables)} tables.")
        
        # Loop through each table and print the first few rows as a preview
        for index, table in enumerate(tables, start=1):
            print(f"\nTable {index}:")
            #print(table.prettify()[:500])  # Display the first 500 characters of the table for a preview
    else:
        print("No tables found. Please check the HTML structure.")
    # Get today's date in the desired format (e.g., YYYY-MM-DD)
    # Find the specific <span> tag with the date
    date_span = soup.find('span', class_='elementor-icon-list-text elementor-post-info__item elementor-post-info__item--type-custom')

    # Extract the date if found and clean it up
    if date_span:
        date_text = date_span.text.strip()
        print(f"Extracted date: {date_text}")
    else:
        print("Date not found in the specified span.")
else:
    print(f"Failed to fetch data. Status code: {r.status_code}")

# Get today's date in the desired format
today_date = date_text

# Select second Table
target_table = tables[1]

# Get today's date in the desired format (e.g., YYYY-MM-DD)
extract_date = datetime.today().strftime('%Y-%m-%d')

print('ETL date:',extract_date)

#Empty data frame

DailyStock = pd.DataFrame(columns=['Date','Security','ISIN code','Closing Price(ZMW)','Price Change','Trades','Volume Traded','Value Traded'])

# Extract data from the targeted table's <tbody>
for row in target_table.find('tbody').find_all('tr'):
    col = row.find_all('td')
    security = col[0].text.strip()
    isin = col[1].text.strip()
    close = col[2].text.strip()
    pc = col[3].text.strip()
    trade = col[4].text.strip()
    volume = col[5].text.strip()
    value = col[6].text.strip()

# Append the extracted data to the DataFrame with today's date
    DailyStock = pd.concat([DailyStock, pd.DataFrame({'Date': [today_date],
                                                  'Security':[security],
                                                  'ISIN code':[isin],
                                                  'Closing Price(ZMW)':[close],
                                                  'Price Change':[pc],
                                                  'Trades':[trade],
                                                  'Volume Traded':[volume],
                                                  'Value Traded':[value]})],ignore_index=True)

# Display Full Data Frame with no truncation
pd.set_option('display.max_rows',None)
pd.set_option('display.max_colwidth',None)

# Change the DataFrame index to start at 1
DailyStock.index += 1

# Display the DataFrame
# print(DailyStock)

# Transform data to fit the desired output format

# Create the fact_daily_stock_prices DataFrame

# Create a copy of the DataFrame to avoid modifying the original data and drop unnecessary columns and rows
fact_daily_stock_prices = DailyStock.copy().drop(columns=['ISIN code'])
fact_daily_stock_prices = fact_daily_stock_prices.iloc[:-1,:]

# Trim extra white spaces from all columns
fact_daily_stock_prices = fact_daily_stock_prices.apply(lambda x: x.str.strip() if x.dtype == "object" else x)

# Convert data types while preserving blank cells as zeroes
fact_daily_stock_prices['Closing Price(ZMW)'] = fact_daily_stock_prices['Closing Price(ZMW)'].str.replace(',', '').astype(float)

# Handle empty values correctly before conversion
fact_daily_stock_prices['Trades'] = pd.to_numeric(fact_daily_stock_prices['Trades'], errors='coerce').fillna(0).astype(int)
fact_daily_stock_prices['Price Change'] = pd.to_numeric(fact_daily_stock_prices['Price Change'], errors='coerce').fillna(0).astype(float)
fact_daily_stock_prices['Volume Traded'] = pd.to_numeric(fact_daily_stock_prices['Volume Traded'].str.replace(',', ''), errors='coerce').fillna(0).astype(float)
fact_daily_stock_prices['Value Traded'] = pd.to_numeric(fact_daily_stock_prices['Value Traded'].str.replace(',', ''), errors='coerce').fillna(0).astype(float)


print(fact_daily_stock_prices)

# Extract Shares Outstanding data from analyst reports (PDF)

def extract_shares_outstanding_from_report(pdf_path, page_number=0, start_row=2):
    """Extracts the Shares Outstanding table from the analyst report PDF, skipping the first `start_row` rows."""
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number]
        tables = page.extract_tables()

        if not tables:
            print("No tables found on the page.")
            return None

        # Extract the first valid table (assuming only one table is relevant)
        table = tables[0]

        if len(table) <= start_row + 1:
            print("Table does not contain enough rows to skip.")
            return None

        # Convert to DataFrame, skipping the first `start_row` rows
        df = pd.DataFrame(table[start_row:], columns=table[start_row]) # Set the next row as the column headers
        df = df[1:].reset_index(drop=True)  # Drop the first row and reset the index

        return df

# Define the path to the analyst report PDF
# Set SHARES_PDF_PATH to a locally downloaded broker closing summary (not shipped with this repo).
pdf_path = os.environ.get('SHARES_PDF_PATH', 'data/closing_summary.pdf')

# Extract the Shares Outstanding data
df_shares = extract_shares_outstanding_from_report(pdf_path, page_number=0, start_row=2)

# Display the extracted data
if df_shares is not None:
    # Display Full Data Frame with no truncation
    pd.set_option('display.max_rows',None)
    pd.set_option('display.max_colwidth',None)    
   #print(df_shares)
else:
    print("No valid data extracted.")

# Copy the extracted data to a new DataFrame for transformation
dim_stock = df_shares.copy()

# Drop the rows by index 0, 1, 21,23, 26,27, 28
dim_stock = dim_stock.drop(index=[0, 1, 21,23,26,27,28], errors='ignore')  # `errors='ignore'` prevents errors if index is missing

# Reset index after dropping rows
dim_stock = dim_stock.reset_index(drop=True)

# Define header renaming dictionary
rename_columns = {
    "Company": "Stock Name",
    "Total\nIssued\nShares": "Outstanding Shares",
    "Closing\nTrade\nPrice": "Closing Price (ZMW)",
    "Day to\nDay\nPrice\nChange\n(ZMW)": "Daily Price Change (ZMW)",
    "Year to\nDate\nPrice Gain\n%": "Year-to-Date Gain (%)",
    "BEST\nBID\nPRICE": "Best Bid Price",
    "BEST\nOFFER\nPRICE": "Best Offer Price",
    "PREVIOUS 12\nMONTHS": "Previous 12 Months High",
    "TOTAL": "Total Trades",
    "Today's\nTraded\nVolume\n(Shares)": "Traded Volume (Shares)",
    "Today's\nTurnover\n(ZMW)": "Turnover (ZMW)",
    "Today's\nTurnover\n(USD)": "Turnover (USD)",
    "DIV\nYIELD\n%": "Dividend Yield (%)",
    "PE\nRATIO": "P/E Ratio",
    "P/BV\nRATIO": "P/BV Ratio",
    "Market\nCap.\n(US$)": "Market Cap (USD)"
}
# Rename the columns
dim_stock = dim_stock.rename(columns=rename_columns)

# Keep only "Stock Name" and "Outstanding Shares"
dim_stock = dim_stock[["Stock Name", "Outstanding Shares"]].copy()

# Create the new record for FARMER (Real Estate Investments Preference Shares)
new_stock = pd.DataFrame([{
    "Stock Name": "FARMER", #Real Estate Investmnts Preference Shares
    "Outstanding Shares": "0"  # Modify the number based on correct data
}])

# Append the new record to the existing DataFrame
dim_stock = pd.concat([dim_stock, new_stock], ignore_index=True)

# Trim whitespace in these columns
dim_stock = dim_stock.apply(lambda x: x.str.strip() if x.dtype == "object" else x)

# Convert "Outstanding Shares" to numeric (integer)
dim_stock["Outstanding Shares"] = pd.to_numeric(dim_stock["Outstanding Shares"].str.replace(' ', ''), errors='coerce').astype(int)

# Replace the specific row value
dim_stock["Stock Name"] = dim_stock["Stock Name"].replace("REAL ESTATE\n(USD PRICE)", "REAL ESTATE (USD PRICE)")

# Change the DataFrame index to start at 1
dim_stock.index += 1

# Ensure Stock Name has no spaces and take first 3 letters
dim_stock["Stock Code"] = dim_stock["Stock Name"].str[:3].str.upper().str.replace(" ", "")

# Generate Stock ID with "STK" prefix + 4-digit zero-padded index + Stock Code
dim_stock["Stock ID"] = "STK" + dim_stock.index.astype(str).str.zfill(4) + "_" + dim_stock["Stock Code"]

# Drop the helper column "Stock Code" after ID creation
dim_stock = dim_stock.drop(columns=["Stock Code"])

# Define mapping of ISIN codes to stock name

isin_code_mapping = {
    "AECI": "ZM0000000284",
    "ATEL": "ZM0000000342",
    "BATA": "ZM0000000102",
    "BATZ": "ZM0000000029",
    "CEC": "ZM0000000136",
    "FARMER": "ZM0000000318",
    "CHILANGA": "ZM0000000011",
    "MADISON": "ZM0000000391",
    "NATBREW": "ZM0000000086",
    "PUMA": "ZM0000000185",
    "SCBL": "ZM0000000094",
    "SHOPRITE": "ZAE000012084",
    "ZAFFICO": "ZM0000000524",
    "ZAMBEEF": "ZM0000000201",
    "ZAMBIA RE": "ZM0000000326",
    "ZAMBREW": "ZM0000000078",
    "ZAMEFA": "ZM0000000243",
    "ZANACO": "ZM0000000250",
    "ZCCM-IH": "ZM0000000037",
    "ZSUG": "ZM0000000052",
    "REAL ESTATE (USD PRICE)": "ZM4000000013",
    "CCAF": "ZM0000000516",
    "PAMODZI": "ZM0000000177"
}

# Add new column "ISIN Code" based on the mapping
dim_stock["ISIN Code"] = dim_stock["Stock Name"].map(isin_code_mapping)

# Define mapping of short stock names to full company names
stock_name_mapping = {
    "AECI": "AECI Mining Explosives Plc",
    "ATEL": "Airtel Networks Zambia Plc",
    "BATA": "Bata Shoe Company Zambia Plc",
    "BATZ": "British American Tobacco Zambia Plc",
    "CEC": "Copperbelt Energy Corporation Plc",
    "CHILANGA": "Chilanga Cement Plc",
    "FARMER": "Real Estate Investments Preference Shares",
    "MADISON": "Madison Financial Services Plc",
    "NATBREW": "National Breweries Plc",
    "PUMA": "Puma Energy Zambia Plc",
    "SCBL": "Standard Chartered Bank Zambia Plc",
    "SHOPRITE": "Shoprite Holdings Ltd",
    "ZAFFICO": "Zambia Forestry and Forest Industries Corporation Plc",
    "ZAMBEEF": "Zambeef Products Plc",
    "ZAMBIA RE": "Zambia Reinsurance Plc",
    "ZAMBREW": "Zambian Breweries Plc",
    "ZAMEFA": "Zamefa (Metal Fabricators of Zambia) Plc",
    "ZANACO": "Zambia National Commercial Bank Plc",
    "ZCCM-IH": "ZCCM Investments Holdings Plc",
    "ZSUG": "Zambia Sugar Plc",
    "REAL ESTATE (USD PRICE)": "Real Estate Investment Zambia Plc (USD)",
    "CCAF": "CEC Africa (CECA) Investments Limited",
    "PAMODZI": "Pamodzi Hotels Plc"
}

# Replace stock names with full company names using the mapping
dim_stock["Stock Name"] = dim_stock["Stock Name"].replace(stock_name_mapping)

# Rename the columns to match the final schema
dim_stock = dim_stock.rename(columns={
    "Stock Name": "stock_name",
    "Outstanding Shares": "shares_outstanding",
    "ISIN Code": "isin_code",
    "Stock ID": "stock_id"
})

# Define the order of columns in the final DataFrame
final_columns = ["stock_id", "stock_name", "shares_outstanding", "isin_code"]

# Reorder the columns based on the final schema
dim_stock = dim_stock[final_columns]

# Display the updated DataFrame
print(dim_stock)
