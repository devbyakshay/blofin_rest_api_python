import hmac
import hashlib
import base64
import json
import requests
import time
import uuid

# blofin auth details
PARAPHRASE = "your_passphrase"
API_KEY = "your_api_key"
SECRET_KEY = "your_secret_key"
BASE_URL = "https://demo-trading-openapi.blofin.com"


# Utility function to generate signature
def generate_signature(method, path, body_json=None):
    """Generates the HMAC-SHA256 signature for a BloFin API request."""
    timestamp = str(int(time.time() * 1000))
    nonce = str(uuid.uuid4())
    
    body_str = json.dumps(body_json) if body_json else ""
    prehash_string = f"{path}{method}{timestamp}{nonce}{body_str}"
    
    hex_signature = hmac.new(
        SECRET_KEY.encode(),
        prehash_string.encode(),
        hashlib.sha256
    ).hexdigest().encode()
    
    signature = base64.b64encode(hex_signature).decode()
    return signature, timestamp, nonce

# Function to make an authenticated request
def make_request(method, path, params=None, body=None):
    """Makes a signed request to the BloFin API."""
    signature, timestamp, nonce = generate_signature(method, path, body)
    
    headers = {
        "ACCESS-KEY": API_KEY,
        "ACCESS-SIGN": signature,
        "ACCESS-TIMESTAMP": timestamp,
        "ACCESS-NONCE": nonce,
        "ACCESS-PASSPHRASE": PASSPHRASE,
        "Content-Type": "application/json"
    }

    url = f"{BASE_URL}{path}"
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, params=params)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=body)
        else:
            print("Unsupported HTTP method.")
            return None
        
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
        return None


def get_positions(inst_id=None):
    """Retrieves all open positions."""
    path = "/api/v1/account/positions"
    response = make_request("GET", path)
    positions_list = []
    
    if response and response.get('code') == '0':
        print("Current Positions:")
        positions_data = response.get('data', [])
        if not positions_data:
            print("No open positions found.")
            return None
            
        for i, pos in enumerate(positions_data):
            if(inst_id is None):
                positions_list.append(pos)
            else:
                if(pos['instId']==inst_id):
                    positions_list.append(pos)
        return positions_list
    else:
        print("Failed to retrieve positions.")
        if response:
            print(json.dumps(response, indent=2))
        return None

def set_tpsl_for_position(inst_id,margin_mode,side,size,tp,sl):
    positions = get_positions()
    if not positions:
        return
    
    body ={
        "instId": inst_id,
        "marginMode": margin_mode,
        "side": side,
        "size":size,      
    }
    if tp:
        body["tpTriggerPrice"] = tp
        body["tpOrderPrice"] = -1
    if sl:
        body["slTriggerPrice"] = sl
        body["slOrderPrice"] = -1
    print(body)
    
    path = "/api/v1/trade/order-tpsl"
    print("Sending payload:", body)
    response = make_request("POST", path, body=body)

    if response and response.get('code') == '0':
        print("TP/SL set successfully.")
        print(json.dumps(response, indent=2))
    else:
        print("Failed to set TP/SL.")
        if response:
            print(json.dumps(response, indent=2))
 
def place_futures_order(inst_id, side, size):
    body = {
        "instId": inst_id,
        "side": side,
        "orderType": 'market',
        "size": size,
        "marginMode": 'cross'
    }
    path = "/api/v1/trade/order"
    response = make_request("POST", path, body=body)

    if response and response.get('code') == '0':
        print("Order placed successfully.")
        print(json.dumps(response, indent=2))
    else:
        print("Failed to place order.")
        if response:
            print(json.dumps(response, indent=2))
            
def place_futures_limit_order(inst_id, side, size,limit_price):
    body = {
        "instId": inst_id,
        "side": side,
        "orderType": 'limit',
        "price": limit_price,
        "size": size,
        "marginMode": 'cross'
    }
    path = "/api/v1/trade/order"
    response = make_request("POST", path, body=body)

    if response and response.get('code') == '0':
        print("Order placed successfully.")
        print(json.dumps(response, indent=2))
    else:
        print("Failed to place order.")
        if response:
            print(json.dumps(response, indent=2))

def open_position(inst_id,size,side,tp,sl,leverage=20):
    if check_position_exists(inst_id):
        print("Position already exists. Please close the existing position before opening a new one.")
        return
    set_leverage(inst_id,leverage=leverage)
    place_futures_order(inst_id, side, size)
    
    time.sleep(1.5)  # Wait for the order to be processed
    positions = get_positions()
    if not positions:
        return
    for pos in positions:
        if pos.get('instId') == inst_id and ((side == 'buy' and float(pos.get('availablePositions', 0)) > 0) or (side == 'sell' and float(pos.get('availablePositions', 0)) < 0)):
            margin_mode = pos.get('marginMode')
            pos_side = 'long' if float(pos.get('availablePositions', 0)) > 0 else 'short'
            side_for_tpsl = 'buy' if pos_side=='short' else 'sell'
            size_for_tpsl = abs(float(pos.get('availablePositions', 0)))
            set_tpsl_for_position(inst_id,margin_mode,side_for_tpsl,size_for_tpsl,tp,sl)
            return
    print("Position not found after order placement.")
    
    
def open_position_limit(inst_id,size,side,tp,sl,leverage=20,limit_price=None):
    if check_position_exists(inst_id):
        print("Position already exists. Please close the existing position before opening a new one.")
        return
    if limit_price is None:
        print("Limit price must be provided for limit orders.")
        return
    set_leverage(inst_id,leverage=leverage)
    place_futures_order(inst_id, side, size,limit_price)
    
    time.sleep(1.5)  # Wait for the order to be processed
    positions = get_positions()
    if not positions:
        return
    for pos in positions:
        if pos.get('instId') == inst_id and ((side == 'buy' and float(pos.get('availablePositions', 0)) > 0) or (side == 'sell' and float(pos.get('availablePositions', 0)) < 0)):
            margin_mode = pos.get('marginMode')
            pos_side = 'long' if float(pos.get('availablePositions', 0)) > 0 else 'short'
            side_for_tpsl = 'buy' if pos_side=='short' else 'sell'
            size_for_tpsl = abs(float(pos.get('availablePositions', 0)))
            set_tpsl_for_position(inst_id,margin_mode,side_for_tpsl,size_for_tpsl,tp,sl)
            return
    print("Position not found after order placement.")
    

def get_active_orders_ids(inst_id=None):
    """Retrieves all incomplete orders under the current account."""
    path = "/api/v1/trade/orders-tpsl-pending"
    # params = {
    #     "instId": inst_id
    # }
    response = make_request("GET", path)
    
    if response and response.get('code') == '0':
        print("Active Orders:")
        orders_data = response.get('data', [])
        if not orders_data:
            print("No active orders found.")
            return None
        ordids = []
        for i, order in enumerate(orders_data):
            if(order['instId']==inst_id):
                ordids.append(order.get('tpslId'))
        return ordids
    else:
        print("Failed to retrieve active orders.")
        if response:
            print(json.dumps(response, indent=2))
        return None

def cancel_tpsl_orders(inst_id):
    ordids = get_active_orders_ids(inst_id)
    if not ordids:
        print("No TP/SL orders to cancel.")
        return
    
    body = []
    for ordid in ordids:
        body.append({
            "tpslId": ordid,
            "instId": inst_id
        })
    path = "/api/v1/trade/cancel-tpsl"
    response = make_request("POST", path, body=body)

    if response and response.get('code') == '0':
        print("TP/SL orders cancelled successfully.")
        print(json.dumps(response, indent=2))
    else:
        print("Failed to cancel TP/SL orders.")
        if response:
            print(json.dumps(response, indent=2))
    
def close_position(inst_id):
    pos = get_positions(inst_id)[0]
    side = 'long' if float(pos.get('availablePositions', 0)) > 0 else 'short'
    body={
    "instId":inst_id,
    "marginMode":"cross",
    "positionSide":side,
    "clientOrderId":""
}
    path = "/api/v1/trade/close-position"
    response = make_request("POST", path, body=body)

    if response and response.get('code') == '0':
        print("positiom closed successfully.")
        print(json.dumps(response, indent=2))
        cancel_tpsl_orders(inst_id)
    else:
        print("Failed to close pos.")
        if response:
            print(json.dumps(response, indent=2))
            
            
def set_leverage(inst_id,leverage):
    body={"instId": inst_id,    "leverage":leverage,    "marginMode":"cross"}
    path = "/api/v1/account/set-leverage"
    response = make_request("POST", path, body=body)

    if response and response.get('code') == '0':
        print("leverage set successfully.")
    else:
        print("Failed to set leverage.")
        if response:
            print(json.dumps(response, indent=2))
            
def get_price_range(inst_id):
    params={"instId": inst_id}
    path = "/api/v1/trade/order/price-range"
    response = make_request("GET", path, params=params)
    print(response)

    if response and response.get('code') == '0':
        print("price range fetch successfully.")
    else:
        print("Failed to get price range.")
        if response:
            print(json.dumps(response, indent=2))


def check_position_exists(inst_id):
    positions = get_positions(inst_id)
    return bool(positions)
