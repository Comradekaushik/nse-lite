# type: ignore
import heapq
import time
import random

from pymongo import ReturnDocument
from collections import defaultdict
from dataclasses import dataclass, asdict
from db_config import get_collection

# Tradebook = get_collection(name='tradebook')
# Wallet = get_collection(name='wallet')
# Portfolio = get_collection(name='portfolio')

@dataclass
class Trade:
    trade_id: int
    buy_id: int
    seller_id: int
    stock_id: int
    quantity: int
    price: int
    timestamp: int

@dataclass
class Order:
    order_id: int
    user_id: int
    stock_id: int
    action: str
    quantity: int
    price: int
    timestamp: int
    status : str
    tie_breaker: float

Counters = Tradebook.database["tradecounters"]
Tradebook.create_index("trade_id", unique=True)

def get_next_trade_id() -> int:
    doc = Counters.find_one_and_update(
        {"_id": "trade_id"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])



def update_pending_qty(user_id: int, stock_id: int, action: str, delta: int) -> None:
    if delta == 0:
        return
    field = "pending_buy" if action == "BUY" else "pending_sell"
    Portfolio.update_one(
        {"user_id": user_id, "stock_id": stock_id},
        {"$inc": {field: delta}},
        upsert=True,
    )


def apply_trade_settlement(
    buyer_id: int,
    seller_id: int,
    stock_id: int,
    quantity: int,
    price: int,
) -> None:
    trade_value = quantity * price

    Wallet.update_one(
        {"user_id": buyer_id},
        {"$inc": {"balance": -trade_value}},
        upsert=True,
    )
    Portfolio.update_one(
        {"user_id": buyer_id, "stock_id": stock_id},
        {"$inc": {"quantity": quantity, "pending_buy": -quantity}},
        upsert=True,
    )

    Wallet.update_one(
        {"user_id": seller_id},
        {"$inc": {"balance": trade_value}},
        upsert=True,
    )
    Portfolio.update_one(
        {"user_id": seller_id, "stock_id": stock_id},
        {"$inc": {"quantity": -quantity, "pending_sell": -quantity}},
        upsert=True,
    )


class OrderMatchingEngine:

    def __init__(self):
        self.buy_queues = defaultdict(list)
        self.sell_queues = defaultdict(list)
        self.stock_notional: dict[int, float | int] = {}
        self.stock_volume: dict[int, int] = {}
        self.stock_market_price: dict[int, float | int] = {}

    def add_to_queue(self, order):

        if order.action == "BUY":
            priority = (
                -order.price,
                order.timestamp,
                order.tie_breaker,
                order.order_id,
                order
            )

            heapq.heappush(self.buy_queues[order.stock_id], priority)

        else:
            priority = (
                order.price,
                order.timestamp,
                order.tie_breaker,
                order.order_id,
                order
            )

            heapq.heappush(self.sell_queues[order.stock_id], priority)

    def get_queue(self, stock_id, action):

        if action == "BUY":
            return self.buy_queues[stock_id]
        elif action == "SELL":
            return self.sell_queues[stock_id]
        else:
            raise ValueError("Action must be BUY or SELL")

    def remove_order(self, stock_id, action, order_id, user_id):

        queue = self.get_queue(stock_id, action)

        for i, item in enumerate(queue):
            order = item[-1]

            if order.order_id == order_id and order.user_id == user_id:
                queue.pop(i)
                heapq.heapify(queue)
                return order

        return None

    def match_order(self, order):

        trades = []

        if order.action == "BUY":
            opposite_queue = self.sell_queues[order.stock_id]
        elif order.action == "SELL":
            opposite_queue = self.buy_queues[order.stock_id]
        else:
            raise ValueError("Action must be BUY or SELL")

        deferred_orders = []

        while order.quantity > 0 and opposite_queue:

            resting_order = opposite_queue[0][-1]

            if order.action == "BUY":
                if order.price < resting_order.price:
                    break
            elif order.action == "SELL":
                if order.price > resting_order.price:
                    break

            heapq.heappop(opposite_queue)

            # Prevent an order from matching against the same user.
            if order.user_id == resting_order.user_id:
                deferred_orders.append(resting_order)
                continue

            matched_quantity = min(order.quantity, resting_order.quantity)
            execution_price = resting_order.price

            if order.action == "BUY":
                buyer_id = order.user_id
                seller_id = resting_order.user_id
            elif order.action == "SELL":
                buyer_id = resting_order.user_id
                seller_id = order.user_id

            trade = Trade(
                trade_id = get_next_trade_id(),
                buyer_id = buyer_id,
                seller_id = seller_id,
                stock_id = order.stock_id,
                quantity = matched_quantity,
                price = execution_price,
                timestamp = order.timestamp
            )

            Tradebook.insert_one(asdict(trade))
            trades.append(asdict(trade))

            apply_trade_settlement(
                buyer_id=buyer_id,
                seller_id=seller_id,
                stock_id=order.stock_id,
                quantity=matched_quantity,
                price=execution_price,
            )

            notional_delta = execution_price * matched_quantity
            self.stock_notional[order.stock_id] = (self.stock_notional.get(order.stock_id, 0) + notional_delta)
            self.stock_volume[order.stock_id] = (self.stock_volume.get(order.stock_id, 0) + matched_quantity)
            self.stock_market_price[order.stock_id] = execution_price

            order.quantity -= matched_quantity
            resting_order.quantity -= matched_quantity

            if resting_order.quantity > 0:
                self.add_to_queue(resting_order)

        for resting_order in deferred_orders:
            self.add_to_queue(resting_order)

        if order.quantity > 0:
            self.add_to_queue(order)
            update_pending_qty(order.user_id, order.stock_id, order.action, order.quantity)

        # if order.quantity == 0:
        #     execution_status = "EXECUTED"
        # elif trades:
        #     execution_status = "PARTIALLY_EXECUTED"
        # else:
        #     execution_status = 'PENDING'

        vol = self.stock_volume.get(order.stock_id, 0)
        notional = self.stock_notional.get(order.stock_id, 0)

        market_price = self.stock_market_price.get(order.stock_id)
        avg_price = (notional / vol) if vol > 0 else None

        return {
            # "order_id": order.order_id,
            # "execution_status": execution_status,
            # "trades": trades,
            # "remaining_quantity": order.quantity,
            "market_price": market_price,
            "avg_price": avg_price,
        }

    def submit_order(self, order_data):

        event_status = order_data["status"].upper()

        if event_status == "ACTIVE":

            action = order_data["action"].upper()

            if action not in ("BUY", "SELL"):
                raise ValueError("Action must be BUY or SELL")

            if order_data["quantity"] <= 0 or order_data["price"] <= 0:
                raise ValueError("Quantity and price must be positive")

            order = Order(
                order_id = order_data["order_id"],
                user_id = order_data["user_id"],
                stock_id = order_data["stock_id"],
                action = action,
                quantity = order_data["quantity"],
                price = order_data["price"],
                timestamp = time.time_ns(),
                tie_breaker = random.random(),
                status = "ACTIVE"
            )

            return self.match_order(order)

        elif event_status == "CANCEL":

            order = self.remove_order(order_data["stock_id"], order_data["action"].upper(), order_data["order_id"], order_data["user_id"])
            
            if order is None:
                return {"order_id": order_data["order_id"], "execution_status": "NOT_FOUND"}

            update_pending_qty(order.user_id, order.stock_id, order.action, -order.quantity)
            return {"order_id": order.order_id, "execution_status": "CANCELLED"}

        elif event_status == "MODIFIED":

            old_order = self.remove_order(order_data["stock_id"], order_data["action"].upper(), order_data["order_id"], order_data["user_id"])

            if old_order is None:
                return {"order_id": order_data["order_id"], "execution_status": "NOT_FOUND"}

            update_pending_qty(old_order.user_id, old_order.stock_id, old_order.action, -old_order.quantity)

            modified_order = Order(
                order_id = old_order.order_id,
                user_id = old_order.user_id,
                stock_id = old_order.stock_id,
                action = old_order.action,
                quantity = order_data["quantity"],
                price = order_data["price"],
                timestamp = time.time_ns(),
                tie_breaker = random.random(),
                status = "ACTIVE"
            )

\
            return self.match_order(modified_order)

        else:
            raise ValueError("Invalid event status")

    # def submit_orders(self, orders):
    #     return [self.submit_order(order_data) for order_data in orders]
