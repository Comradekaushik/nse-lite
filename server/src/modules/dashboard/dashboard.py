import json
from datetime import datetime
import time
from tabulate import tabulate

from pymongo import ReturnDocument
# from db import db
from circuit_limits import get_limits, price_within_limits
from db_config import Users, Wallet, Stocks, Orders, Portfolio, Counters




def next_order_id():
    counter = Counters.find_one_and_update(
        {"_id": "order_id"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return counter["seq"]


def show_orders(user_id):
    orders = Orders.find({"user_id": user_id, "status": "ACTIVE"}).sort("order_id", 1)
    print("\n----- Your Active Orders -----")
    rows = []
    for o in orders:
        t = datetime.fromtimestamp(o["time"] / 1_000_000_000).strftime("%Y-%m-%d %H:%M:%S")
        rows.append([o["order_id"], o["action"], o["stock_id"], o["quantity"], o["price"], t])
    if not rows:
        print("No active orders.")
        return
    print(tabulate(rows, headers=["Order", "Action", "Stock", "Qty", "Price", "Time"], tablefmt="grid"))


def home(user_id):
    # Account name
    user = Users.find_one({"user_id": user_id})

    # Wallet balance
    wallet = Wallet.find_one({"user_id": user_id})
    if wallet is None:
        wallet = {"user_id": user_id, "balance": 0}
        Wallet.insert_one(dict(wallet))

    # Top 5 stocks (highest market price first)
    stocks = Stocks.find().sort("current_market_price", -1).limit(5)
    rows = [[s["stock_id"], s["stock_ticker"], s["current_market_price"]] for s in stocks]

    print("\n===== HOME =====")
    print(f"Account Name  : {user['user_name']}")
    print(f"Wallet Balance: {wallet['balance']}")
    print("\nStocks")
    print(tabulate(rows, headers=["Stock ID", "Ticker", "Price"], tablefmt="grid"))

    view_portfolio(user_id)


def ask_int(prompt):
    # keeps asking until the user types a positive whole number
    while True:
        value = input(prompt).strip()
        if value.isdigit() and int(value) > 0:
            return int(value)
        print("Please enter a positive whole number.")

def add_money(user_id):
    wallet = Wallet.find_one({"user_id": user_id})
    print(f"\nCurrent balance: {wallet['balance']}")

    amount = ask_int("Enter amount to add: ")
    Wallet.update_one({"user_id": user_id}, {"$inc": {"balance": amount}})

    wallet = Wallet.find_one({"user_id": user_id})
    print(f"Added {amount}. New balance: {wallet['balance']}")


def buy(user_id):
    print("\n===== BUY =====")
    wallet = Wallet.find_one({"user_id": user_id})
    print(f"Wallet balance: {wallet['balance']}")

    # 1. Choose the stock
    print("ID   Ticker   Price")
    for s in Stocks.find().sort("stock_id", 1):
        print(f"{s['stock_id']:<4} {s['stock_ticker']:<8} {s['current_market_price']}")

    stock_id = ask_int("Enter stock ID: ")
    stock = Stocks.find_one({"stock_id": stock_id})
    if stock is None:
        print("Stock not found.")
        return

    # 2. Show the circuit limits, then ask the price
    lower, upper = get_limits(stock_id)
    print(f"{stock['stock_ticker']}: lower circuit {lower:.2f}, upper circuit {upper:.2f}")
    price = ask_int("Enter bidding price: ")
    ok, message = price_within_limits(stock_id, price)
    if not ok:
        print(message)
        return

    # 3. Quantity
    quantity = ask_int("Enter quantity: ")

    # 4. Wallet must cover price x quantity
    wallet = Wallet.find_one({"user_id": user_id})
    cost = price * quantity
    if wallet["balance"] < cost:
        print(f"Not enough balance. Cost is {cost}, your balance is {wallet['balance']}.")
        return

    # 5. Cannot buy a stock that you have a pending sell order for
    holding = Portfolio.find_one({"user_id": user_id, "stock_id": stock_id})
    if holding and holding.get("pending_sell_stock", 0) > 0:
        print("You have a pending SELL order for this stock. You cannot buy it now.")
        return

    # 6. Confirm
    print(f"\nBuy {quantity} x {stock['stock_ticker']} at {price} = {cost}")
    if input("Confirm? (y/n): ").strip().lower() != "y":
        print("Order cancelled.")
        return

    # 7. Build the JSON for the OME, save the order, record the pending quantity
    order = {
        "order_id": next_order_id(),
        "user_id": user_id,
        "stock_id": stock_id,
        "action": "BUY",
        "quantity": quantity,
        "price": price,
        "time": time.time_ns(),
        "status": "ACTIVE",
    }
    Orders.insert_one(dict(order))   # a copy, because insert_one adds an _id to what it saves
    Portfolio.update_one(
        {"user_id": user_id, "stock_id": stock_id},
        {
            "$inc": {"pending_buy_stock": quantity},
            "$setOnInsert": {"quantity": 0, "pending_sell_stock": 0},
        },
        upsert=True,
    )

    print("\nOrder sent to OME:")
    print(json.dumps(order, indent=4))


def sell(user_id):
    print("\n===== SELL =====")

    # 1. Show only the stocks this user owns
    holdings = list(Portfolio.find({"user_id": user_id, "quantity": {"$gt": 0}}))
    if not holdings:
        print("You do not own any stocks.")
        return

    print("ID   Ticker   Owned   Pending sell")
    for h in holdings:
        s = Stocks.find_one({"stock_id": h["stock_id"]})
        print(f"{h['stock_id']:<4} {s['stock_ticker']:<8} {h['quantity']:<7} {h.get('pending_sell_stock', 0)}")

    stock_id = ask_int("Enter stock ID: ")
    holding = Portfolio.find_one({"user_id": user_id, "stock_id": stock_id})
    if holding is None or holding["quantity"] <= 0:
        print("You do not own this stock.")
        return
    stock = Stocks.find_one({"stock_id": stock_id})

    # 2. Cannot sell a stock that you have a pending buy order for
    if holding.get("pending_buy_stock", 0) > 0:
        print("You have a pending BUY order for this stock. You cannot sell it now.")
        return

    # 3. Show the circuit limits, then ask the asking price
    lower, upper = get_limits(stock_id)
    print(f"{stock['stock_ticker']}: lower circuit {lower:.2f}, upper circuit {upper:.2f}")
    price = ask_int("Enter asking price: ")
    ok, message = price_within_limits(stock_id, price)
    if not ok:
        print(message)
        return

    # 4. Quantity must not exceed what is still free to sell
    available = holding["quantity"] - holding.get("pending_sell_stock", 0)
    quantity = ask_int("Enter quantity: ")
    if quantity > available:
        print(f"You can sell at most {available} of this stock.")
        return

    # 5. Confirm
    print(f"\nSell {quantity} x {stock['stock_ticker']} at {price} = {price * quantity}")
    if input("Confirm? (y/n): ").strip().lower() != "y":
        print("Order cancelled.")
        return

    # 6. Build the JSON for the OME, save the order, record the pending quantity
    order = {
        "order_id": next_order_id(),
        "user_id": user_id,
        "stock_id": stock_id,
        "action": "SELL",
        "quantity": quantity,
        "price": price,
        "time": time.time_ns(),
        "status": "ACTIVE",
    }
    Orders.insert_one(dict(order))
    Portfolio.update_one(
        {"user_id": user_id, "stock_id": stock_id},
        {"$inc": {"pending_sell_stock": quantity}},
    )

    print("\nOrder sent to OME:")
    print(json.dumps(order, indent=4))

def ask_int_keep(prompt, current):
    # press Enter to keep the current value
    while True:
        value = input(f"{prompt} (Enter to keep {current}): ").strip()
        if value == "":
            return current
        if value.isdigit() and int(value) > 0:
            return int(value)
        print("Please enter a positive whole number.")


def pick_order(user_id):
    # shows the user's active orders and returns the one they choose
    show_orders(user_id)
    if Orders.count_documents({"user_id": user_id, "status": "ACTIVE"}) == 0:
        return None
    order_id = ask_int("Enter order ID: ")
    order = Orders.find_one({"order_id": order_id, "user_id": user_id, "status": "ACTIVE"})
    if order is None:
        print("No active order with that ID.")
    return order


def cancel_order(user_id):
    print("\n===== CANCEL ORDER =====")
    order = pick_order(user_id)
    if order is None:
        return

    print(f"\nCancel order {order['order_id']}: {order['action']} {order['quantity']} "
          f"of stock {order['stock_id']} at {order['price']}")
    if input("Confirm? (y/n): ").strip().lower() != "y":
        print("Not cancelled.")
        return

    request = {
        "order_id": order["order_id"],
        "user_id": user_id,
        "stock_id": order["stock_id"],
        "action": order["action"],
        "quantity": order["quantity"],
        "price": order["price"],
        "time": time.time_ns(),
        "status": "CANCEL",
    }

    # give the pending quantity back and close the order
    field = "pending_buy_stock" if order["action"] == "BUY" else "pending_sell_stock"
    Portfolio.update_one(
        {"user_id": user_id, "stock_id": order["stock_id"]},
        {"$inc": {field: -order["quantity"]}},
    )
    Orders.update_one({"order_id": order["order_id"]}, {"$set": {"status": "CANCELLED"}})

    print("\nCancel request sent to OME:")
    print(json.dumps(request, indent=4))


def modify_order(user_id):
    print("\n===== MODIFY ORDER =====")
    order = pick_order(user_id)
    if order is None:
        return

    stock_id = order["stock_id"]

    # New price, within the circuit limits
    lower, upper = get_limits(stock_id)
    print(f"Circuit limits: lower {lower:.2f}, upper {upper:.2f}")
    price = ask_int_keep("New price", order["price"])
    ok, msg = price_within_limits(stock_id, price)
    if not ok:
        print(msg)
        return

    # New quantity
    quantity = ask_int_keep("New quantity", order["quantity"])

    if order["action"] == "BUY":
        wallet = Wallet.find_one({"user_id": user_id})
        cost = price * quantity
        if wallet["balance"] < cost:
            print(f"Not enough balance. Cost is {cost}, your balance is {wallet['balance']}.")
            return
        field = "pending_buy_stock"
    else:
        holding = Portfolio.find_one({"user_id": user_id, "stock_id": stock_id})
        # shares free to sell = owned - pending sell, plus this order's own quantity
        max_qty = holding["quantity"] - holding.get("pending_sell_stock", 0) + order["quantity"]
        if quantity > max_qty:
            print(f"You can sell at most {max_qty} of this stock.")
            return
        field = "pending_sell_stock"

    if price == order["price"] and quantity == order["quantity"]:
        print("Nothing changed.")
        return

    print(f"\nModify order {order['order_id']}: "
          f"{order['quantity']} @ {order['price']}  ->  {quantity} @ {price}")
    if input("Confirm? (y/n): ").strip().lower() != "y":
        print("Not modified.")
        return

    now = time.time_ns()
    request = {
        "order_id": order["order_id"],
        "user_id": user_id,
        "stock_id": stock_id,
        "action": order["action"],
        "quantity": quantity,
        "price": price,
        "time": now,
        "status": "MODIFY",
    }

    # pending count changes by the difference in quantity
    Portfolio.update_one(
        {"user_id": user_id, "stock_id": stock_id},
        {"$inc": {field: quantity - order["quantity"]}},
    )
    Orders.update_one(
        {"order_id": order["order_id"]},
        {"$set": {"price": price, "quantity": quantity, "time": now}},
    )

    print("\nModify request sent to OME:")
    print(json.dumps(request, indent=4))

def view_portfolio(user_id):
    print("\n----- Your Portfolio -----")
    holdings = list(Portfolio.find({"user_id": user_id}).sort("stock_id", 1))
    if not holdings:
        print("You have no holdings yet.")
        return

    rows = []
    total = 0
    for h in holdings:
        s = Stocks.find_one({"stock_id": h["stock_id"]})
        price = s["current_market_price"]
        value = h["quantity"] * price
        total += value
        rows.append([
            h["stock_id"],
            s["stock_ticker"],
            h["quantity"],
            h.get("pending_buy_stock", 0),
            h.get("pending_sell_stock", 0),
            price,
            value,
        ])

    headers = ["Stock ID", "Ticker", "Owned", "Pending Buy", "Pending Sell", "Market Price", "Value"]
    print(tabulate(rows, headers=headers, tablefmt="grid"))
    print(f"Total value of owned stocks: {total}")

        
def dashboard(user_id):
    home(user_id)
    while True:
        print("\n1. Buy\n2. Sell\n3. My portfolio\n4. My active orders\n5. Modify order\n6. Cancel order\n7. Add money\n8. Log out")
        choice = input("Choose: ").strip()
        if choice == "1":
            buy(user_id)
        elif choice == "2":
            sell(user_id)
        elif choice == "3":
            view_portfolio(user_id)
        elif choice == "4":
            show_orders(user_id)
        elif choice == "5":
            modify_order(user_id)
        elif choice == "6":
            cancel_order(user_id)
        elif choice == "7":
            add_money(user_id)
        elif choice == "8":
            break
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    dashboard(1)

# buy and sell stocks, view portfolio, and view transaction history will be implemented in the future.
# cancel/ modify: 
#  buy or sell :json
# cant buy what u sell and cant sell what u buy, :the same user cann’t order for both buy and sell for the same stock id
# circuit limits 


# Status: Modeify/cancel

# Cancelling: add a status equal to cancel or modify 
