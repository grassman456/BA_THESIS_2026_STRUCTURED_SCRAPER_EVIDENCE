import requests
from bs4 import BeautifulSoup
import json
import csv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

class ExtractorModel:
    def __init__(self):
        self.table_index = -1
        # Maps integer column index to a string output label
        self.column_mapping = {}
        self.url = ""

    def save(self, filepath):
        data = {
            "table_index": self.table_index,
            "column_mapping": self.column_mapping,
            "url": self.url
        }
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
            
    def load(self, filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.table_index = data.get("table_index", -1)
        raw_mapping = data.get("column_mapping", {})
        self.column_mapping = {int(k): v for k, v in raw_mapping.items()}
        self.url = data.get("url", "")

def parse_html_table(table_elem):
    """
    Parses a BeautifulSoup table element into a 2D list.
    Handles general tr/td/th layout.
    """
    rows_data = []
    trs = table_elem.find_all('tr')
    for tr in trs:
        row = []
        cells = tr.find_all(['td', 'th'])
        for cell in cells:
            row.append(cell.get_text(strip=True))
        if row: # Ignore empty tr elements
            rows_data.append(row)
            
    if not rows_data:
        return []
        
    # Pad rows to max length to ensure rectangular data
    max_len = max(len(r) for r in rows_data)
    for row in rows_data:
        while len(row) < max_len:
            row.append("")
            
    return rows_data

def fetch_tables(url):
    """
    Fetches the URL and extracts all tables as 2D lists.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
    except Exception as e:
        raise Exception(f"Failed to fetch {url}: {e}")
        
    soup = BeautifulSoup(response.text, 'html.parser')
    tables = soup.find_all('table')
    
    parsed_tables = []
    for table_elem in tables:
        parsed_table = parse_html_table(table_elem)
        if parsed_table:
            parsed_tables.append(parsed_table)
            
    return parsed_tables

def extract_data_with_model(url, model: ExtractorModel):
    """
    Extracts tabular data from the given URL using the saved model configuration.
    Returns list of dicts representing the extracted rows.
    """
    try:
        tables = fetch_tables(url)
    except Exception as e:
        logger.error(str(e))
        return [] 
        
    if not tables:
        return []
        
    if model.table_index < 0 or model.table_index >= len(tables):
        logger.error(f"Table index {model.table_index} not found on page {url}")
        return []
        
    target_table = tables[model.table_index]
    
    results = []
    for row in target_table:
        row_dict = {}
        has_data = False
        for col_idx, label in model.column_mapping.items():
            value = ""
            if col_idx < len(row):
                value = row[col_idx]
            row_dict[label] = value
            if value:
                has_data = True
                
        if has_data:
            results.append(row_dict)
            
    return results

def save_to_csv(data_list, filepath, ordered_headers):
    """
    Saves a list of dictionaries to a CSV file matching the ordered_headers keys.
    """
    if not data_list:
        return
        
    with open(filepath, 'w', encoding='utf-8', newline='') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=ordered_headers)
        writer.writeheader()
        writer.writerows(data_list)
