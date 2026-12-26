NORMAL = "Fridge cooling nahi ho rahi, near Lotus School, 9 am"
CASES = [
    (1, ["7"], "held", "Invalid key"),
    (2, ["no answer"], "held", "No answer"),
    (3, ["1", "Actually, I will not be home"], "human", "Customer unavailable"),
    (4, ["3", "Come sometime after lunch, maybe"], "clarify", "Missing"),
    (5, ["3", NORMAL], "alternative", "Requested slot full"),
    (6, ["1", "Burning smell from the appliance"], "human", "Urgent"),
    (7, ["1", "How much will the repair cost?"], "human", "Insufficient"),
    (8, ["Do not call me again"], "opt_out", "Contact"),
    (
        9,
        ["1", "Fridge cooling nahi ho rahi, near Lotus School, 2 pm"],
        "confirmed",
        "Accepted",
    ),
    (1, ["2"], "cancelled", "Customer cancelled"),
    (11, ["accept"], "confirmed", "Accepted"),
    (
        10,
        ["3", "What is the inspection fee?", "AC leaking, near City Mall, 4 pm"],
        "confirmed",
        "Accepted",
    ),
]
