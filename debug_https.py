#!/usr/bin/env python3
"""
Debug the HTTPS redirect issue
"""

import requests
import urllib3

# Disable SSL warnings for testing
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def debug_https_issue():
    """Debug the HTTPS redirect issue"""
    
    print("🔍 Debugging HTTPS redirect issue...")
    
    # Test with explicit HTTP and allow redirects
    try:
        response = requests.get(
            "http://127.0.0.1:5001/api/v1/health",
            allow_redirects=False,
            timeout=5
        )
        print(f"Direct HTTP (no redirects): {response.status_code}")
        print(f"Headers: {dict(response.headers)}")
        
        if response.status_code in [301, 302, 307, 308]:
            print(f"Redirect location: {response.headers.get('Location', 'No location')}")
        
    except Exception as e:
        print(f"Error: {str(e)}")
    
    # Test with following redirects
    try:
        response = requests.get(
            "http://127.0.0.1:5001/api/v1/health",
            allow_redirects=True,
            timeout=5,
            verify=False  # Ignore SSL verification
        )
        print(f"With redirects: {response.status_code}")
        print(f"Final URL: {response.url}")
        print(f"Response: {response.text[:200]}")
        
    except Exception as e:
        print(f"Error with redirects: {str(e)}")
    
    # Test the root endpoint
    try:
        response = requests.get(
            "http://127.0.0.1:5001/",
            allow_redirects=False,
            timeout=5
        )
        print(f"Root endpoint: {response.status_code}")
        
    except Exception as e:
        print(f"Root endpoint error: {str(e)}")

if __name__ == "__main__":
    debug_https_issue()
