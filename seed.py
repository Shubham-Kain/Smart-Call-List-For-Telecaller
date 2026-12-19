"""Idempotent synthetic data seeder for Finequs Smart Call List."""

from datetime import timedelta
from sqlalchemy.orm import Session
from app.database import SessionLocal, init_db
from app.models.call_log import CallLog
from app.models.lead import Lead
from app.utils_time import now_ist


def seed_database(db: Session | None = None) -> int:
    """Insert 32 synthetic leads and sample call logs if the database is empty.

    Safe to run repeatedly without creating duplicate records.
    Returns the number of leads inserted.
    """
    owns_session = db is None
    if owns_session:
        init_db()
        db = SessionLocal()

    assert db is not None
    try:
        existing_count = db.query(Lead).count()
        if existing_count > 0:
            return 0

        now = now_ist()
        today_later_1 = now + timedelta(hours=1, minutes=30)
        today_later_2 = now + timedelta(hours=3)
        today_later_3 = now + timedelta(hours=4, minutes=30)
        # Ensure "later today" stays on the same IST calendar day if near midnight
        end_of_today = now.replace(hour=23, minute=45, second=0, microsecond=0)
        today_later_1 = min(today_later_1, end_of_today)
        today_later_2 = min(today_later_2, end_of_today)
        today_later_3 = min(today_later_3, end_of_today)

        leads_spec = [
            # --- P0: Overdue Callbacks (4 leads) ---
            {
                "name": "Aarav Deshmukh",
                "phone_masked": "+91 9000X XX101",
                "loan_amount": 850000,
                "source": "Website",
                "status": "callback",
                "interest_level": "hot",
                "follow_up_at": now - timedelta(days=2, hours=2),
                "last_contacted_at": now - timedelta(days=3),
                "created_at": now - timedelta(days=7),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Interested in business expansion loan of 8.5L. Asked for ROI details.",
                        "called_at": now - timedelta(days=5),
                    },
                    {
                        "outcome": "callback",
                        "notes": "Requested callback with final EMI sheet after discussing with partner.",
                        "called_at": now - timedelta(days=3),
                        "follow_up_at": now - timedelta(days=2, hours=2),
                    },
                ],
            },
            {
                "name": "Priya Nair",
                "phone_masked": "+91 9000X XX102",
                "loan_amount": 450000,
                "source": "Partner App",
                "status": "callback",
                "interest_level": "warm",
                "follow_up_at": now - timedelta(days=1, hours=1),
                "last_contacted_at": now - timedelta(days=2),
                "created_at": now - timedelta(days=6),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Was in a meeting. Asked to call back next day afternoon.",
                        "called_at": now - timedelta(days=2),
                        "follow_up_at": now - timedelta(days=1, hours=1),
                    }
                ],
            },
            {
                "name": "Rohan Kulkarni",
                "phone_masked": "+91 9000X XX103",
                "loan_amount": 1200000,
                "source": "Loan Aggregator",
                "status": "callback",
                "interest_level": "hot",
                "follow_up_at": now - timedelta(hours=3),
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=4),
                "calls": [
                    {
                        "outcome": "no_answer",
                        "notes": "Ring no response at 11 AM.",
                        "called_at": now - timedelta(days=2),
                    },
                    {
                        "outcome": "callback",
                        "notes": "Confirmed 12L home renovation loan need. Promised to keep PAN & ITR ready.",
                        "called_at": now - timedelta(days=1),
                        "follow_up_at": now - timedelta(hours=3),
                    },
                ],
            },
            {
                "name": "Sneha Iyer",
                "phone_masked": "+91 9000X XX104",
                "loan_amount": 300000,
                "source": "Referral",
                "status": "callback",
                "interest_level": "warm",
                "follow_up_at": now - timedelta(minutes=45),
                "last_contacted_at": now - timedelta(hours=20),
                "created_at": now - timedelta(days=5),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Comparing processing fees with another lender, asked to call back today morning.",
                        "called_at": now - timedelta(hours=20),
                        "follow_up_at": now - timedelta(minutes=45),
                    }
                ],
            },
            # --- P1: Callbacks Due Today (3 leads) ---
            {
                "name": "Vikramaditya Joshi",
                "phone_masked": "+91 9000X XX105",
                "loan_amount": 600000,
                "source": "Direct Campaign",
                "status": "callback",
                "interest_level": "hot",
                "follow_up_at": today_later_1,
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=3),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Needs personal loan for medical expenses. Asked for callback later today.",
                        "called_at": now - timedelta(days=1),
                        "follow_up_at": today_later_1,
                    }
                ],
            },
            {
                "name": "Meera Krishnan",
                "phone_masked": "+91 9000X XX106",
                "loan_amount": 250000,
                "source": "Website",
                "status": "callback",
                "interest_level": "warm",
                "follow_up_at": today_later_2,
                "last_contacted_at": now - timedelta(days=2),
                "created_at": now - timedelta(days=5),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Checking salary slip availability with HR. Call back later today.",
                        "called_at": now - timedelta(days=2),
                        "follow_up_at": today_later_2,
                    }
                ],
            },
            {
                "name": "Siddharth Verma",
                "phone_masked": "+91 9000X XX107",
                "loan_amount": 950000,
                "source": "Partner App",
                "status": "callback",
                "interest_level": "hot",
                "follow_up_at": today_later_3,
                "last_contacted_at": now - timedelta(hours=18),
                "created_at": now - timedelta(days=4),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Reviewed tenure options (36 vs 48 months). Wants final quote today.",
                        "called_at": now - timedelta(hours=18),
                        "follow_up_at": today_later_3,
                    }
                ],
            },
            # --- P2: Hot Interested Leads (5 leads, including tie-breaker cases) ---
            {
                "name": "Ananya Chatterjee",
                "phone_masked": "+91 9000X XX108",
                "loan_amount": 1500000,
                "source": "Website",
                "status": "interested",
                "interest_level": "hot",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=4),
                "created_at": now - timedelta(days=8),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Very keen on 15L SME working capital loan. Ready to upload GST returns.",
                        "called_at": now - timedelta(days=4),
                    }
                ],
            },
            {
                "name": "Karan Malhotra",
                "phone_masked": "+91 9000X XX109",
                "loan_amount": 700000,
                "source": "Referral",
                "status": "interested",
                "interest_level": "hot",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=2),
                "created_at": now - timedelta(days=6),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Wants quick disbursal within 48 hours. CIBIL score reported above 760.",
                        "called_at": now - timedelta(days=2),
                    }
                ],
            },
            {
                "name": "Divya Menon",
                "phone_masked": "+91 9000X XX110",
                "loan_amount": 500000,
                "source": "Loan Aggregator",
                "status": "interested",
                "interest_level": "hot",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(hours=10),
                "created_at": now - timedelta(days=3),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Confirmed loan requirement of 5L for clinic equipment.",
                        "called_at": now - timedelta(hours=10),
                    }
                ],
            },
            {
                "name": "Arjun Sengupta",
                "phone_masked": "+91 9000X XX111",
                "loan_amount": 1100000,
                "source": "Partner App",
                "status": "interested",
                "interest_level": "hot",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(days=2),
                "calls": [],
            },
            {
                "name": "Neha Kapoor",
                "phone_masked": "+91 9000X XX112",
                "loan_amount": 400000,
                "source": "Direct Campaign",
                "status": "interested",
                "interest_level": "hot",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=5),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Pre-approved offer discussed; awaiting bank statement PDF.",
                        "called_at": now - timedelta(days=1),
                    }
                ],
            },
            # --- P3: Warm Interested Leads (5 leads) ---
            {
                "name": "Rahul Sharma",
                "phone_masked": "+91 9000X XX113",
                "loan_amount": 350000,
                "source": "Website",
                "status": "interested",
                "interest_level": "warm",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=5),
                "created_at": now - timedelta(days=9),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Interested in 3.5L personal loan next month after bonus payout.",
                        "called_at": now - timedelta(days=5),
                    }
                ],
            },
            {
                "name": "Pooja Deshpande",
                "phone_masked": "+91 9000X XX114",
                "loan_amount": 550000,
                "source": "Loan Aggregator",
                "status": "interested",
                "interest_level": "warm",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=3),
                "created_at": now - timedelta(days=7),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Asked for interest rate comparison between 24 and 36 month tenures.",
                        "called_at": now - timedelta(days=3),
                    }
                ],
            },
            {
                "name": "Manish Tiwari",
                "phone_masked": "+91 9000X XX115",
                "loan_amount": 200000,
                "source": "Referral",
                "status": "interested",
                "interest_level": "warm",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=4),
                "calls": [
                    {
                        "outcome": "no_answer",
                        "notes": "First call unanswered.",
                        "called_at": now - timedelta(days=2),
                    },
                    {
                        "outcome": "answered",
                        "notes": "Spoke briefly; wants to think over EMI of 9,200/month.",
                        "called_at": now - timedelta(days=1),
                    },
                ],
            },
            {
                "name": "Kavita Reddy",
                "phone_masked": "+91 9000X XX116",
                "loan_amount": 750000,
                "source": "Partner App",
                "status": "interested",
                "interest_level": "warm",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(hours=12),
                "created_at": now - timedelta(days=3),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Exploring balance transfer for existing high-interest loan.",
                        "called_at": now - timedelta(hours=12),
                    }
                ],
            },
            {
                "name": "Nikhil Bansal",
                "phone_masked": "+91 9000X XX117",
                "loan_amount": 480000,
                "source": "Direct Campaign",
                "status": "interested",
                "interest_level": "warm",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(days=2),
                "calls": [],
            },
            # --- P4: New Leads (never contacted, 5 leads) ---
            {
                "name": "Ishita Bose",
                "phone_masked": "+91 9000X XX118",
                "loan_amount": 320000,
                "source": "Website",
                "status": "new",
                "interest_level": "unknown",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(days=3),
                "calls": [],
            },
            {
                "name": "Gaurav Mehta",
                "phone_masked": "+91 9000X XX119",
                "loan_amount": 900000,
                "source": "Loan Aggregator",
                "status": "new",
                "interest_level": "unknown",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(days=2),
                "calls": [],
            },
            {
                "name": "Tanvi Gokhale",
                "phone_masked": "+91 9000X XX120",
                "loan_amount": 180000,
                "source": "Partner App",
                "status": "new",
                "interest_level": "unknown",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(days=1),
                "calls": [],
            },
            {
                "name": "Abhishek Saxena",
                "phone_masked": "+91 9000X XX121",
                "loan_amount": 650000,
                "source": "Referral",
                "status": "new",
                "interest_level": "unknown",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(hours=8),
                "calls": [],
            },
            {
                "name": "Shruti Hegde",
                "phone_masked": "+91 9000X XX122",
                "loan_amount": 520000,
                "source": "Direct Campaign",
                "status": "new",
                "interest_level": "unknown",
                "follow_up_at": None,
                "last_contacted_at": None,
                "created_at": now - timedelta(hours=3),
                "calls": [],
            },
            # --- P5: Cold Leads (3 leads) ---
            {
                "name": "Deepak Chawla",
                "phone_masked": "+91 9000X XX123",
                "loan_amount": 150000,
                "source": "Loan Aggregator",
                "status": "interested",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=6),
                "created_at": now - timedelta(days=10),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Just browsing rates, no immediate borrowing plan.",
                        "called_at": now - timedelta(days=6),
                    }
                ],
            },
            {
                "name": "Swati Agarwal",
                "phone_masked": "+91 9000X XX124",
                "loan_amount": 420000,
                "source": "Website",
                "status": "new",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=4),
                "created_at": now - timedelta(days=8),
                "calls": [
                    {
                        "outcome": "no_answer",
                        "notes": "No answer on two attempts; voicemail left.",
                        "called_at": now - timedelta(days=4),
                    }
                ],
            },
            {
                "name": "Harishankar Pillai",
                "phone_masked": "+91 9000X XX125",
                "loan_amount": 280000,
                "source": "Partner App",
                "status": "interested",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=2),
                "created_at": now - timedelta(days=5),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "May need funds next quarter; currently not urgent.",
                        "called_at": now - timedelta(days=2),
                    }
                ],
            },
            # --- Upcoming Callbacks (future days, 3 leads) ---
            {
                "name": "Ritika Bhatia",
                "phone_masked": "+91 9000X XX126",
                "loan_amount": 800000,
                "source": "Website",
                "status": "callback",
                "interest_level": "hot",
                "follow_up_at": now + timedelta(days=1, hours=2),
                "last_contacted_at": now - timedelta(hours=5),
                "created_at": now - timedelta(days=3),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Travelling today; scheduled firm callback for tomorrow.",
                        "called_at": now - timedelta(hours=5),
                        "follow_up_at": now + timedelta(days=1, hours=2),
                    }
                ],
            },
            {
                "name": "Saurabh Mishra",
                "phone_masked": "+91 9000X XX127",
                "loan_amount": 550000,
                "source": "Referral",
                "status": "callback",
                "interest_level": "warm",
                "follow_up_at": now + timedelta(days=2, hours=4),
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=4),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Requested call in two days after salary credit.",
                        "called_at": now - timedelta(days=1),
                        "follow_up_at": now + timedelta(days=2, hours=4),
                    }
                ],
            },
            {
                "name": "Lakshmi Narayanan",
                "phone_masked": "+91 9000X XX128",
                "loan_amount": 1000000,
                "source": "Direct Campaign",
                "status": "callback",
                "interest_level": "warm",
                "follow_up_at": now + timedelta(days=4),
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=6),
                "calls": [
                    {
                        "outcome": "callback",
                        "notes": "Waiting for property valuation report before next discussion.",
                        "called_at": now - timedelta(days=1),
                        "follow_up_at": now + timedelta(days=4),
                    }
                ],
            },
            # --- Excluded: Not Interested (2 leads) ---
            {
                "name": "Varun Khanna",
                "phone_masked": "+91 9000X XX129",
                "loan_amount": 300000,
                "source": "Loan Aggregator",
                "status": "not_interested",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=5),
                "calls": [
                    {
                        "outcome": "not_interested",
                        "notes": "Already secured loan from existing bank. Not interested.",
                        "called_at": now - timedelta(days=1),
                    }
                ],
            },
            {
                "name": "Nandini Rao",
                "phone_masked": "+91 9000X XX130",
                "loan_amount": 220000,
                "source": "Website",
                "status": "not_interested",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=2),
                "created_at": now - timedelta(days=6),
                "calls": [
                    {
                        "outcome": "not_interested",
                        "notes": "Changed mind about taking a personal loan.",
                        "called_at": now - timedelta(days=2),
                    }
                ],
            },
            # --- Excluded: Opted Out (2 leads) ---
            {
                "name": "Rajeshwar Singh",
                "phone_masked": "+91 9000X XX131",
                "loan_amount": 500000,
                "source": "Direct Campaign",
                "status": "opted_out",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=3),
                "created_at": now - timedelta(days=9),
                "calls": [
                    {
                        "outcome": "not_interested",
                        "notes": "Requested Do Not Disturb / opt-out from all future calls.",
                        "called_at": now - timedelta(days=3),
                    }
                ],
            },
            {
                "name": "Farhan Qureshi",
                "phone_masked": "+91 9000X XX132",
                "loan_amount": 400000,
                "source": "Partner App",
                "status": "opted_out",
                "interest_level": "cold",
                "follow_up_at": None,
                "last_contacted_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=4),
                "calls": [
                    {
                        "outcome": "answered",
                        "notes": "Asked to remove number from call list immediately.",
                        "called_at": now - timedelta(days=1),
                    }
                ],
            },
        ]

        inserted = 0
        for item in leads_spec:
            calls_data = item.pop("calls", [])
            lead = Lead(**item)
            db.add(lead)
            db.flush()  # Obtain lead.id

            for c in calls_data:
                call_log = CallLog(
                    lead_id=lead.id,
                    outcome=c["outcome"],
                    notes=c["notes"],
                    called_at=c["called_at"],
                    follow_up_at=c.get("follow_up_at"),
                )
                db.add(call_log)
            inserted += 1

        db.commit()
        return inserted
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    count = seed_database()
    if count:
        print(f"Seeded {count} fictional leads successfully.")
    else:
        print("Database already contains leads; skipping seed.")
