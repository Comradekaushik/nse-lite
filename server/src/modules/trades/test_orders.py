import random
from matching import *  # type: ignore


def reset_engine(eng: OrderMatchingEngine, clear_db: bool = False):  # type: ignore
    eng.buy_queues.clear()
    eng.sell_queues.clear()
    eng.stock_notional.clear()
    eng.stock_volume.clear()
    eng.stock_market_price.clear()
    if clear_db:
        Tradebook.delete_many({})  # type: ignore
        Wallet.delete_many({})  # type: ignore
        Portfolio.delete_many({})  # type: ignore
        Counters.delete_many({})  # type: ignore


def run_tests():
    eng = OrderMatchingEngine()  # type: ignore

    def run_case(case_no, desc, fn, clear_db=False):
        reset_engine(eng, clear_db=clear_db)
        try:
            out = fn(eng)
            print(f"Case {case_no:02d} ({desc}): {out}")
        except Exception as exc:
            print(f"Case {case_no:02d} ({desc}): {type(exc).__name__}: {exc}")

    # 1. Nothing on the other side: BUY arrives, no SELLs
    run_case(1, "Empty opposite side", lambda e: e.submit_order({
        "order_id": 1, "user_id": 10, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"
    }))

    # 2. Prices don't cross: SELL @ 200, BUY @ 100
    def c2(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 200, "status": "ACTIVE"})
        return e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"})
    run_case(2, "Prices don't cross", c2)

    # 3. Equal prices: SELL @ 100, BUY @ 100
    def c3(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 100, "status": "ACTIVE"})
        return e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"})
    run_case(3, "Equal prices", c3)

    # 4. New order bigger than resting: BUY 10 @ 102 vs SELL 4 @ 99 and SELL 4 @ 101
    def c4(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 4, "price": 99, "status": "ACTIVE"})
        e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "SELL", "quantity": 4, "price": 101, "status": "ACTIVE"})
        return e.submit_order({"order_id": 3, "user_id": 12, "stock_id": 1, "action": "BUY", "quantity": 10, "price": 102, "status": "ACTIVE"})
    run_case(4, "Incoming bigger than resting", c4)

    # 5. New order smaller than resting: SELL 10 @ 100, BUY 3 @ 100
    def c5(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 10, "price": 100, "status": "ACTIVE"})
        res = e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 3, "price": 100, "status": "ACTIVE"})
        resting_qty = e.sell_queues[1][0][-1].quantity
        return {"res": res, "resting_sell_qty_left": resting_qty}
    run_case(5, "Incoming smaller than resting", c5)

    # 6. Same price, different times (explicitly spaced timestamps)
    def c6(e):
        e.add_to_queue(Order(1, 10, 1, "SELL", 3, 100, 1000, "ACTIVE", 0.5))  # type: ignore
        e.add_to_queue(Order(2, 11, 1, "SELL", 3, 100, 2000, "ACTIVE", 0.5))  # type: ignore
        return e.submit_order({"order_id": 3, "user_id": 12, "stock_id": 1, "action": "BUY", "quantity": 3, "price": 100, "status": "ACTIVE"})
    run_case(6, "Same price, different times", c6)

    # 7. Same price + identical timestamp: tie_breaker decides when timestamps tie
    def c7(e):
        first_won = 0
        for _ in range(200):
            e.buy_queues.clear()
            e.sell_queues.clear()
            Tradebook.delete_many({})  # type: ignore
            e.add_to_queue(Order(1, 10, 1, "SELL", 1, 100, 5000, "ACTIVE", random.random()))  # type: ignore
            e.add_to_queue(Order(2, 11, 1, "SELL", 1, 100, 5000, "ACTIVE", random.random()))  # type: ignore
            e.submit_order({"order_id": 3, "user_id": 12, "stock_id": 1, "action": "BUY", "quantity": 1, "price": 100, "status": "ACTIVE"})
            trade = Tradebook.find_one({}, {"_id": 0}, sort=[("_id", -1)])  # type: ignore
            if trade and trade.get("sell_id") == 10:
                first_won += 1
        return f"order 1 won {first_won}/200 on exact timestamp tie"
    run_case(7, "Same price, identical timestamp tie-breaker", c7, clear_db=True)

    # 8. Mixed timestamp types in heap tuple (int vs str) -> TypeError on comparison
    def c8(e):
        e.add_to_queue(Order(1, 10, 1, "SELL", 2, 100, 1700000000, "ACTIVE", 0.1))  # type: ignore
        e.add_to_queue(Order(2, 11, 1, "SELL", 2, 100, "1700000001", "ACTIVE", 0.2))  # type: ignore
        return e.submit_order({"order_id": 3, "user_id": 12, "stock_id": 1, "action": "BUY", "quantity": 2, "price": 100, "status": "ACTIVE"})
    run_case(8, "Mixed timestamp types", c8)

    # 9. Same user on both sides (user 9 sells, then user 9 buys)
    def c9(e):
        e.submit_order({"order_id": 1, "user_id": 9, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 100, "status": "ACTIVE"})
        res = e.submit_order({"order_id": 2, "user_id": 9, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"})
        return {"res": res, "sell_q_len": len(e.sell_queues[1]), "buy_q_len": len(e.buy_queues[1])}
    run_case(9, "Same user both sides (deferred re-queue)", c9)

    # 10. Error mid-matching after heappop (e.g. Tradebook.insert_one raises)
    def c10(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 100, "status": "ACTIVE"})
        orig_insert = Tradebook.insert_one  # type: ignore
        def boom(_doc):
            raise RuntimeError("DB write failed mid-match")
        Tradebook.insert_one = boom  # type: ignore
        try:
            e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"})
        finally:
            Tradebook.insert_one = orig_insert  # type: ignore
        return {"sell_q_after_crash": len(e.sell_queues[1])}
    run_case(10, "Error mid-matching after pop", c10)

    # 11. Cancelled order via status="CANCEL"
    def c11(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 100, "status": "ACTIVE"})
        cancel_res = e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "status": "CANCEL"})
        buy_res = e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"})
        return {"cancel": cancel_res, "after_buy": buy_res}
    run_case(11, "Cancel top order", c11)

    # 12. Partly filled order modified via status="MODIFIED"
    def c12(e):
        e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 10, "price": 100, "status": "ACTIVE"})
        e.submit_order({"order_id": 2, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 3, "price": 100, "status": "ACTIVE"})
        mod_res = e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 4, "price": 105, "status": "MODIFIED"})
        return {"mod_res": mod_res, "sell_q_len": len(e.sell_queues[1])}
    run_case(12, "Modify partially filled order", c12)

    # 13. Duplicate order_id submitted twice
    def c13(e):
        r1 = e.submit_order({"order_id": 77, "user_id": 10, "stock_id": 1, "action": "BUY", "quantity": 2, "price": 95, "status": "ACTIVE"})
        r2 = e.submit_order({"order_id": 77, "user_id": 10, "stock_id": 1, "action": "BUY", "quantity": 2, "price": 95, "status": "ACTIVE"})
        return {"r1": r1, "r2": r2, "buy_q_len": len(e.buy_queues[1])}
    run_case(13, "Duplicate order_id", c13)

    # 14. Unknown stock_id (e.g. 99)
    run_case(14, "Unknown stock_id 99", lambda e: e.submit_order({
        "order_id": 1, "user_id": 10, "stock_id": 99, "action": "BUY", "quantity": 2, "price": 100, "status": "ACTIVE"
    }))

    # 15. Wrong quantity types: float 2.5 and str "4"
    def c15(e):
        r_float = e.submit_order({"order_id": 1, "user_id": 10, "stock_id": 1, "action": "BUY", "quantity": 2.5, "price": 90, "status": "ACTIVE"})
        r_str = e.submit_order({"order_id": 2, "user_id": 10, "stock_id": 1, "action": "BUY", "quantity": "4", "price": 90, "status": "ACTIVE"})
        return (r_float, r_str)
    run_case(15, "Wrong quantity types (float & str)", c15)

    # 16. Resting SELL sets pending_sell, then BUY settles wallet & portfolio
    def c16(e):
        e.submit_order({"order_id": 101, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 100, "status": "ACTIVE"})
        p_after_sell = Portfolio.find_one({"user_id": 10, "stock_id": 1}, {"_id": 0})  # type: ignore
        res = e.submit_order({"order_id": 102, "user_id": 11, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 100, "status": "ACTIVE"})
        return {
            "p_after_sell": p_after_sell,
            "res": res,
            "buyer_wallet": Wallet.find_one({"user_id": 11}, {"_id": 0}),  # type: ignore
            "seller_wallet": Wallet.find_one({"user_id": 10}, {"_id": 0}),  # type: ignore
            "buyer_port": Portfolio.find_one({"user_id": 11, "stock_id": 1}, {"_id": 0}),  # type: ignore
            "seller_port": Portfolio.find_one({"user_id": 10, "stock_id": 1}, {"_id": 0}),  # type: ignore
        }
    run_case(16, "Resting sell pending -> full settlement", c16, clear_db=True)

    # 17. Resting BUY pending_buy decreases on CANCEL
    def c17(e):
        e.submit_order({"order_id": 201, "user_id": 20, "stock_id": 1, "action": "BUY", "quantity": 4, "price": 90, "status": "ACTIVE"})
        before_cancel = Portfolio.find_one({"user_id": 20, "stock_id": 1}, {"_id": 0})  # type: ignore
        e.submit_order({"order_id": 201, "user_id": 20, "stock_id": 1, "action": "BUY", "status": "CANCEL"})
        after_cancel = Portfolio.find_one({"user_id": 20, "stock_id": 1}, {"_id": 0})  # type: ignore
        return {"before_cancel": before_cancel, "after_cancel": after_cancel}
    run_case(17, "Cancel resting BUY releases pending_buy", c17, clear_db=True)

    # 18. MODIFIED releases old pending qty and applies new qty/match
    def c18(e):
        e.submit_order({"order_id": 301, "user_id": 30, "stock_id": 1, "action": "SELL", "quantity": 6, "price": 120, "status": "ACTIVE"})
        before_mod = Portfolio.find_one({"user_id": 30, "stock_id": 1}, {"_id": 0})  # type: ignore
        e.submit_order({"order_id": 301, "user_id": 30, "stock_id": 1, "action": "SELL", "quantity": 2, "price": 100, "status": "MODIFIED"})
        after_mod = Portfolio.find_one({"user_id": 30, "stock_id": 1}, {"_id": 0})  # type: ignore
        return {"before_mod": before_mod, "after_mod": after_mod}
    run_case(18, "Modify resting SELL updates pending_sell", c18, clear_db=True)

    # 19. Crossing but non-exact prices: BUY @ 105 sweeps SELL @ 98 and SELL @ 101
    def c19(e):
        e.submit_order({"order_id": 401, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 4, "price": 98, "status": "ACTIVE"})
        e.submit_order({"order_id": 402, "user_id": 11, "stock_id": 1, "action": "SELL", "quantity": 6, "price": 101, "status": "ACTIVE"})
        res = e.submit_order({"order_id": 403, "user_id": 12, "stock_id": 1, "action": "BUY", "quantity": 10, "price": 105, "status": "ACTIVE"})
        return {
            "res": res,
            "expected_market_price": 101,
            "expected_avg_price": (4 * 98 + 6 * 101) / 10,  # 99.8
        }
    run_case(19, "Crossing non-exact prices (price-time improvement)", c19, clear_db=True)

from matching import *  # type: ignore


def run_single_test():
    eng = OrderMatchingEngine()  # type: ignore
    eng.buy_queues.clear()
    eng.sell_queues.clear()
    eng.stock_notional.clear()
    eng.stock_volume.clear()
    eng.stock_market_price.clear()

    orders = [
        {"order_id": 1, "user_id": 10, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 100, "status": "ACTIVE"},
        {"order_id": 2, "user_id": 11, "stock_id": 1, "action": "SELL", "quantity": 4, "price": 102, "status": "ACTIVE"},
        {"order_id": 3, "user_id": 12, "stock_id": 1, "action": "SELL", "quantity": 6, "price": 105, "status": "ACTIVE"},
        {"order_id": 4, "user_id": 13, "stock_id": 1, "action": "BUY", "quantity": 3, "price": 98, "status": "ACTIVE"},
        {"order_id": 5, "user_id": 14, "stock_id": 1, "action": "BUY", "quantity": 7, "price": 101, "status": "ACTIVE"},
        {"order_id": 6, "user_id": 15, "stock_id": 1, "action": "BUY", "quantity": 4, "price": 105, "status": "ACTIVE"},
        {"order_id": 7, "user_id": 16, "stock_id": 1, "action": "SELL", "quantity": 5, "price": 103, "status": "ACTIVE"},
        {"order_id": 8, "user_id": 17, "stock_id": 1, "action": "BUY", "quantity": 6, "price": 104, "status": "ACTIVE"},
        {"order_id": 9, "user_id": 18, "stock_id": 1, "action": "SELL", "quantity": 3, "price": 102, "status": "ACTIVE"},
        {"order_id": 10, "user_id": 19, "stock_id": 1, "action": "BUY", "quantity": 5, "price": 106, "status": "ACTIVE"},
    ]

    for o in orders:
        res = eng.submit_order(o)
        print(f"Order {o['order_id']} ({o['action']} {o['quantity']} @ {o['price']}): {res}")

    print("Final stock_market_price:", eng.stock_market_price.get(1))
    vol = eng.stock_volume.get(1, 0)
    notional = eng.stock_notional.get(1, 0)
    print("Final stock_volume:", vol, "Final stock_notional:", notional, "VWAP:", notional / vol if vol else None)


if __name__ == "__main__":
    run_single_test()
    # run_tests()