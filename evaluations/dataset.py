from deepeval.dataset import EvaluationDataset, Golden

goldens = [
    # Golden(
    #     input="Can I get a refund on my first annual subscription?",
    #     expected_output="Yes, if requested within 14 calendar days of purchase. Consumed implementation fees are deducted. Approved refunds are processed in 7-10 business days to the original payment method.",
    #     additional_metadata={"id": "G01", "category": "single_fact", "source_ids": ["FIN-202"]},
    # ),
    Golden(
        input="What is the total annual cost, including GST, for a Growth plan with 30 users billed annually?",
        expected_output="INR 77,867.96. Base: 4,999 x 12 = 59,988, less the 15percent annual discount = 50,989.80. Five extra seats: 5 x 250 x 12 = 15,000 (not discounted). Subtotal 65,989.80, plus 18% GST.",
        additional_metadata={"id": "G02", "category": "calculation", "source_ids": ["SAL-101"]},
    ),
    Golden(
        input="We are on Enterprise and uptime was 98.5percent last month. What credit do we get?",
        expected_output="A credit of 10% of the monthly base fee, because uptime was below 99percent but at least 95%. The claim must be made within 30 days. Planned maintenance with 48-hour notice is excluded.",
        additional_metadata={"id": "G03", "category": "conditional", "source_ids": ["SUP-201"]},
    ),
    Golden(
        input="I want to take 5 consecutive working days of annual leave. What do I need to do?",
        expected_output="Give 10 calendar days' notice, since the leave exceeds 3 consecutive working days, and get your manager's approval.",
        additional_metadata={"id": "G04", "category": "conditional", "source_ids": ["HR-101"]},
    ),
    Golden(
        input="Who by name has to approve an expense of INR 35,000?",
        expected_output="Rohan Das, the finance head. Expenses from INR 10,001 to 50,000 need finance head approval.",
        additional_metadata={"id": "G05", "category": "multi_document", "source_ids": ["FIN-301", "COR-001"]},
    ),
    Golden(
        input="Can a sales manager give a customer a 20% discount on top of the annual billing discount?",
        expected_output="No. Discretionary discounts cannot stack with the annual discount. Also, a sales manager can approve only up to 10%; above 10% needs COO approval, with a maximum of 25%.",
        additional_metadata={"id": "G06", "category": "policy_trap", "source_ids": ["SAL-102"]},
    ),
    Golden(
        input="I'm a Starter customer and production is down. Will I get a response within 30 minutes?",
        expected_output="No. The 30-minute P1 response applies to Enterprise. Starter gets email support only, during business hours, with a first response within 2 business days, and has no contractual uptime SLA.",
        additional_metadata={"id": "G07", "category": "false_premise", "source_ids": ["SUP-201"]},
    ),
    Golden(
        input="How many weeks of maternity leave does BluePeak offer?",
        expected_output="The knowledge base does not specify maternity leave. Please contact HR.",
        additional_metadata={"id": "G08", "category": "unanswerable", "source_ids": []},
    ),
    Golden(
        input="How many P1 support tickets are currently open?",
        expected_output="8 open P1 tickets (as of the 2026-11-30 snapshot).",
        additional_metadata={"id": "G09", "category": "csv_aggregation", "source_ids": ["support_tickets.csv", "README"]},
    ),
    Golden(
        input="Which Enterprise accounts are marked At risk?",
        expected_output="Three accounts: ACC-014, ACC-035 and ACC-056.",
        additional_metadata={"id": "G10", "category": "csv_filter", "source_ids": ["customer_accounts.csv"]},
    ),
]

dataset = EvaluationDataset(goldens=goldens)