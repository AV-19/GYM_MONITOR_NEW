import os
from datetime import timedelta

from core import (db, now_utc, iso, new_id, hash_password, add_months, notify, logger)

GYM_IMG = "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?w=1200&q=80"
GYM_IMG2 = "https://images.unsplash.com/photo-1571902943202-507ec2618e8f?w=1200&q=80"
GYM_IMG3 = "https://images.unsplash.com/photo-1517836357463-d25dfeac3438?w=1200&q=80"
LOGO1 = "https://images.unsplash.com/photo-1583454110551-21f2fa2afe61?w=300&q=80"
LOGO2 = "https://images.unsplash.com/photo-1526506118085-60ce8714f8c5?w=300&q=80"


def plans(base):
    return [
        {"plan_id": new_id("plan"), "name": "Monthly", "duration_months": 1, "price": base,
         "description": "Full gym access, 1 month"},
        {"plan_id": new_id("plan"), "name": "Quarterly", "duration_months": 3, "price": base * 2.7,
         "description": "3 months + 1 free personal training session"},
        {"plan_id": new_id("plan"), "name": "Half Yearly", "duration_months": 6, "price": base * 5,
         "description": "6 months + diet consultation"},
        {"plan_id": new_id("plan"), "name": "Yearly", "duration_months": 12, "price": base * 9,
         "description": "12 months, best value + free merchandise"},
    ]


async def seed_demo():
    if await db.gyms.count_documents({}) > 0:
        return
    logger.info("Seeding GYM MONITOR demo data")
    admin_email = os.environ.get("ADMIN_EMAIL", "owner@fitzone.in")
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin@123")

    owner = {"user_id": new_id("user"), "name": "Demo Gym Owner", "email": admin_email,
             "phone": "9800000001", "password_hash": hash_password(admin_password), "role": "admin",
             "profile_photo": None, "dob": None, "gender": "male", "email_verified": True,
             "phone_verified": True, "auth_provider": "password",
             "created_at": iso(now_utc()), "updated_at": iso(now_utc())}
    await db.users.update_one({"email": admin_email}, {"$set": owner}, upsert=True)
    owner = await db.users.find_one({"email": admin_email}, {"_id": 0})

    gym1 = {
        "gym_id": new_id("gym"), "owner_id": owner["user_id"], "name": "FitZone Fitness Center",
        "logo": LOGO1, "cover_image": GYM_IMG,
        "description": "Premium 12,000 sq ft strength and conditioning facility with certified trainers, "
                       "functional zone and recovery studio.",
        "address": "2nd Floor, Orion Plaza, MG Road, Bengaluru", "city": "Bengaluru",
        "latitude": 12.9752, "longitude": 77.6069, "phone": "9800000001", "email": "hello@fitzone.in",
        "opening_hours": "5:00 AM - 11:00 PM",
        "weekly_schedule": ["Mon-Fri: 5:00 AM - 11:00 PM", "Sat: 6:00 AM - 10:00 PM",
                            "Sun: 7:00 AM - 2:00 PM"],
        "facilities": ["Air Conditioned", "Personal Training", "Steam Room", "Locker Room",
                       "Cardio Zone", "CrossFit Box", "Parking", "Wi-Fi"],
        "equipment": ["Treadmills", "Ellipticals", "Smith Machine", "Power Racks", "Dumbbells 2-50kg",
                      "Cable Crossover", "Leg Press", "Rowing Machines", "Battle Ropes"],
        "rules": ["Carry your own towel", "Re-rack weights after use", "Gym shoes mandatory"],
        "photos": [GYM_IMG, GYM_IMG2, GYM_IMG3], "plans": plans(1500),
        "rating": 4.7, "review_count": 214, "reminder_days": 7, "created_at": iso(now_utc()),
    }
    gym2 = {
        "gym_id": new_id("gym"), "owner_id": owner["user_id"], "name": "Iron Temple Gym",
        "logo": LOGO2, "cover_image": GYM_IMG2,
        "description": "Hardcore powerlifting and bodybuilding gym with competition-grade equipment.",
        "address": "Plot 14, Sector 18, Noida", "city": "Noida",
        "latitude": 28.5706, "longitude": 77.3272, "phone": "9800000002", "email": "info@irontemple.in",
        "opening_hours": "6:00 AM - 10:30 PM",
        "weekly_schedule": ["Mon-Sat: 6:00 AM - 10:30 PM", "Sun: Closed"],
        "facilities": ["Powerlifting Platform", "Sauna", "Supplement Bar", "Locker Room", "Parking"],
        "equipment": ["Deadlift Platforms", "Competition Benches", "Kettlebells", "Hack Squat",
                      "Dumbbells 2-70kg"],
        "rules": ["Chalk allowed in lifting zone only", "No dropping dumbbells"],
        "photos": [GYM_IMG2, GYM_IMG3], "plans": plans(1200),
        "rating": 4.5, "review_count": 98, "reminder_days": 5, "created_at": iso(now_utc()),
    }
    await db.gyms.insert_many([dict(gym1), dict(gym2)])

    today = now_utc().date()
    monthly = gym1["plans"][0]
    quarterly = gym1["plans"][1]
    yearly = gym1["plans"][3]
    demo_members = [
        ("Rahul Sharma", "rahul@example.com", "9811111111", monthly, -20, "paid"),
        ("Priya Menon", "priya@example.com", "9822222222", quarterly, -85, "paid"),
        ("Arjun Nair", "arjun@example.com", "9833333333", monthly, -35, "due"),
        ("Sneha Kapoor", "sneha@example.com", "9844444444", monthly, -70, "overdue"),
        ("Vikram Singh", "vikram@example.com", "9855555555", yearly, -3, "paid"),
    ]
    member_ids = []
    for idx, (name, email, phone, plan, offset, pay) in enumerate(demo_members):
        user = {"user_id": new_id("user"), "name": name, "email": email, "phone": phone,
                "password_hash": hash_password("User@123"), "role": "user", "profile_photo": None,
                "dob": "1995-05-12", "gender": "male" if idx % 2 == 0 else "female",
                "email_verified": True, "phone_verified": True, "auth_provider": "password",
                "created_at": iso(now_utc()), "updated_at": iso(now_utc())}
        await db.users.insert_one(dict(user))
        start = today + timedelta(days=offset)
        expiry = add_months(start, plan["duration_months"])
        membership = {
            "membership_id": new_id("mem"), "member_code": f"GM-FIT-{1001 + idx}",
            "user_id": user["user_id"], "gym_id": gym1["gym_id"], "gym_name": gym1["name"],
            "member_name": name, "phone": phone, "email": email,
            "plan_id": plan["plan_id"], "plan_name": plan["name"],
            "plan_duration": plan["duration_months"], "fee": plan["price"],
            "start_date": start.isoformat(), "expiry_date": expiry.isoformat(),
            "next_due_date": expiry.isoformat(), "status": "active",
            "payment_status": "paid" if pay == "paid" else "due",
            "address": "Bengaluru", "emergency_contact": "9899999999",
            "created_at": iso(now_utc() + timedelta(days=offset)),
        }
        if pay == "overdue":
            membership["next_due_date"] = (today - timedelta(days=9)).isoformat()
        if pay == "paid":
            count = await db.payments.count_documents({"gym_id": gym1["gym_id"]})
            await db.payments.insert_one({
                "payment_id": new_id("pay"), "receipt_number": f"RCPT-{today.year}-{1001 + count}",
                "user_id": user["user_id"], "gym_id": gym1["gym_id"], "gym_name": gym1["name"],
                "membership_id": membership["membership_id"], "member_name": name,
                "amount": plan["price"], "payment_method": ["Cash", "UPI", "Card"][idx % 3],
                "payment_date": start.isoformat(), "period_start": start.isoformat(),
                "period_end": expiry.isoformat(), "plan_name": plan["name"], "status": "paid",
                "notes": "Demo payment", "recorded_by": owner["user_id"], "created_at": iso(now_utc()),
            })
        await db.memberships.insert_one(dict(membership))
        member_ids.append((user, membership))

    # a brand new member (joined 2 days ago, expiring soon variant handled by Vikram)
    await db.membership_requests.insert_one({
        "request_id": new_id("req"), "user_id": member_ids[0][0]["user_id"], "gym_id": gym2["gym_id"],
        "gym_name": gym2["name"], "name": "Rahul Sharma", "phone": "9811111111",
        "email": "rahul@example.com", "gender": "male", "dob": "1995-05-12",
        "address": "Bengaluru", "emergency_contact": "9899999999",
        "plan_id": gym2["plans"][0]["plan_id"], "plan_name": "Monthly",
        "plan_price": gym2["plans"][0]["price"], "plan_duration": 1,
        "start_date": today.isoformat(), "message": "Interested in evening batch",
        "status": "pending", "created_at": iso(now_utc()),
    })
    await notify(owner["user_id"], "membership_request", "New Membership Request",
                 "Rahul Sharma wants to join Iron Temple Gym (Monthly plan).", gym2["gym_id"])

    posts = [
        ("Treadmill #3 is not working", "The belt stops suddenly while running. Please check.",
         "Equipment", "open", GYM_IMG3),
        ("AC not cooling in the weights area", "It gets very stuffy after 7 PM.", "Electricity",
         "in_progress", None),
        ("Water cooler on 2nd floor empty", "No drinking water since morning.", "Water", "resolved", None),
    ]
    for i, (title, desc, cat, status, img) in enumerate(posts):
        user = member_ids[i][0]
        post = {"post_id": new_id("post"), "user_id": user["user_id"], "gym_id": gym1["gym_id"],
                "title": title, "description": desc, "category": cat, "image": img, "video": None,
                "status": status, "likes": [m[0]["user_id"] for m in member_ids[:i + 2]],
                "confirmations": [m[0]["user_id"] for m in member_ids[:i + 1]],
                "admin_response": "Technician scheduled." if status == "in_progress" else None,
                "created_at": iso(now_utc() - timedelta(days=i + 1))}
        await db.posts.insert_one(dict(post))
        await db.comments.insert_one({"comment_id": new_id("cmt"), "post_id": post["post_id"],
                                     "user_id": member_ids[(i + 1) % 5][0]["user_id"],
                                     "comment": "Facing the same issue!",
                                     "created_at": iso(now_utc() - timedelta(hours=6))})
        await notify(user["user_id"], "issue_status", "Issue update",
                     f"'{title}' is now {status.replace('_', ' ').upper()}.", gym1["gym_id"])

    for user, membership in member_ids:
        await notify(user["user_id"], "request_accepted", "Membership Approved",
                     f"Your membership at {gym1['name']} is ACTIVE ({membership['plan_name']}).",
                     gym1["gym_id"])
    logger.info("Demo data seeded")
