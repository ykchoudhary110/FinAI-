import sqlite3
import time
import math
import re
from collections import Counter

# 1. THE 12 PRIMARY STATUTORY INSTRUMENTS IN THE PROTOTYPE CORPUS
CORPUS_DOCS = [
    {
        "doc_id": "DOC_01",
        "section_header": "Section 115BAC - Default New Tax Regime Slabs and Progressive Tax Rates",
        "act_title": "Income Tax Act, 1961 (Amended by Finance Act)",
        "topic_tags": "section 115bac new tax regime slabs income tax rates standard deduction default regime",
        "ay": "AY 2025-26 / 2026-27",
        "body_text": (
            "Under Section 115BAC of the Income Tax Act, 1961, the default New Tax Regime prescribes progressive income tax slabs "
            "for individual and HUF taxpayers. Salaried individuals are eligible for a standard deduction of Rs 75,000 under Section 16(ia). "
            "Under the default regime, Chapter VI-A deductions including Section 80C, Section 80D, and Section 24(b) housing loan interest "
            "for self-occupied property are disallowed. Progressive tax rates apply across statutory income brackets."
        )
    },
    {
        "doc_id": "DOC_02",
        "section_header": "Section 87A - Statutory Tax Rebate and Marginal Relief for Resident Individuals",
        "act_title": "Income Tax Act, 1961",
        "topic_tags": "section 87a tax rebate marginal relief zero tax threshold new regime old regime",
        "ay": "AY 2025-26 / 2026-27",
        "body_text": (
            "Section 87A of the Income Tax Act, 1961 provides a 100 percent tax rebate to resident individual taxpayers whose total "
            "taxable income does not exceed the statutory rebate ceiling (Rs 7,00,000 under Finance (No. 2) Act, 2024 for AY 2025-26; "
            "extended up to Rs 12,00,000 under the 2025-26 slab schedule in the New Regime, and Rs 5,00,000 in the Old Regime). "
            "Marginal relief ensures that incremental tax payable does not exceed incremental income above the rebate threshold."
        )
    },
    {
        "doc_id": "DOC_03",
        "section_header": "Section 80C - Deductions for Life Insurance, PPF, EPF, and ELSS Investments",
        "act_title": "Income Tax Act, 1961",
        "topic_tags": "section 80c deduction ppf epf life insurance premium elss tuition fees old tax regime",
        "ay": "AY 2025-26",
        "body_text": (
            "Section 80C of the Income Tax Act, 1961 permits a maximum deduction of up to Rs 1,50,000 from gross total income under "
            "the Old Tax Regime for specified savings and investments, including Employees Provident Fund (EPF), Public Provident Fund (PPF), "
            "life insurance premiums, Equity Linked Savings Schemes (ELSS), and principal repayment of home loans. Section 80C is not "
            "available to taxpayers opting for the default New Tax Regime under Section 115BAC."
        )
    },
    {
        "doc_id": "DOC_04",
        "section_header": "Section 80D - Deduction for Medical and Health Insurance Premiums",
        "act_title": "Income Tax Act, 1961",
        "topic_tags": "section 80d health insurance medical insurance premium senior citizen preventive health checkup",
        "ay": "AY 2025-26",
        "body_text": (
            "Section 80D of the Income Tax Act, 1961 allows deductions under the Old Tax Regime for health insurance premiums paid "
            "for self, spouse, dependent children (up to Rs 25,000, or Rs 50,000 for senior citizens) and parents (additional Rs 25,000 "
            "or Rs 50,000 for senior citizens), including up to Rs 5,000 for preventive health checkups. Disallowed under Section 115BAC."
        )
    },
    {
        "doc_id": "DOC_05",
        "section_header": "Section 24(b) and Section 10(13A) - Housing Loan Interest and House Rent Allowance (HRA)",
        "act_title": "Income Tax Act, 1961",
        "topic_tags": "section 24b home loan interest self occupied property hra exemption section 10 13a rent paid metro",
        "ay": "AY 2025-26",
        "body_text": (
            "Section 24(b) allows a deduction of up to Rs 2,00,000 on housing loan interest for self-occupied property under the Old Tax Regime. "
            "Section 10(13A) read with Rule 2A governs House Rent Allowance (HRA) exemption, calculated as the minimum of: (a) actual HRA received, "
            "(b) 50 percent of basic salary in metro cities (40 percent in non-metros), and (c) actual rent paid minus 10 percent of basic salary."
        )
    },
    {
        "doc_id": "DOC_06",
        "section_header": "Finance (No. 2) Act, 2024 - Capital Gains Rationalization (Sections 111A & 112A) and Presumptive Taxation (44AD/44ADA)",
        "act_title": "Finance (No. 2) Act, 2024 / Income Tax Act, 1961",
        "topic_tags": "finance act 2024 stcg 20 percent ltcg 12.5 percent section 111a 112a presumptive tax 44ad 44ada",
        "ay": "AY 2025-26",
        "body_text": (
            "The Finance (No. 2) Act, 2024 revised Short-Term Capital Gains (STCG) tax on listed equity under Section 111A to 20 percent, "
            "and Long-Term Capital Gains (LTCG) under Section 112A to 12.5 percent above an annual exemption limit of Rs 1,25,000. "
            "Additionally, Section 44ADA prescribes a 50 percent presumptive profit rate for professionals (gross receipts up to Rs 75 lakh), "
            "while Section 44AD prescribes 6 percent for digital turnover and 8 percent for cash turnover for small businesses."
        )
    },
    {
        "doc_id": "DOC_07",
        "section_header": "Section 16 - Eligibility and Cumulative Conditions for Taking Input Tax Credit (ITC)",
        "act_title": "Central Goods and Services Tax (CGST) Act, 2017",
        "topic_tags": "section 16 cgst act input tax credit itc eligibility four conditions gstr 2b invoice receipt tax paid",
        "ay": "FY 2024-25 / 2025-26",
        "body_text": (
            "Under Section 16(2) of the CGST Act, 2017, a registered person is entitled to Input Tax Credit (ITC) only if four cumulative "
            "conditions are fulfilled: (a) possession of a valid tax invoice or debit note issued by a registered supplier; (b) actual receipt "
            "of the goods or services; (c) the tax charged in respect of such supply has been actually paid to the Government; and "
            "(d) furnishing of the statutory return under Section 39 and appearance of the credit in Form GSTR-2B."
        )
    },
    {
        "doc_id": "DOC_08",
        "section_header": "Section 17(5) - Apportionment of Credit and Blocked Input Tax Credits",
        "act_title": "Central Goods and Services Tax (CGST) Act, 2017",
        "topic_tags": "section 17 5 blocked credit motor vehicle car food beverages outdoor catering club health insurance gift",
        "ay": "FY 2024-25 / 2025-26",
        "body_text": (
            "Section 17(5) of the CGST Act, 2017 explicitly blocks Input Tax Credit (ITC) on specified items notwithstanding business use: "
            "Section 17(5)(a) blocks passenger motor vehicles (seating capacity up to 13 persons); Section 17(5)(b)(i) blocks food, beverages, "
            "and outdoor catering; Section 17(5)(b)(ii) blocks health, fitness, and club memberships; Section 17(5)(b)(iii) blocks rent-a-cab "
            "and travel benefits; and Section 17(5)(h) blocks goods lost, stolen, destroyed, or given as gifts or free samples."
        )
    },
    {
        "doc_id": "DOC_09",
        "section_header": "Section 31 and Rule 86B - Tax Invoice Mandates and 1 Percent Minimum Cash GST Payment",
        "act_title": "CGST Act, 2017 and CGST Rules, 2017",
        "topic_tags": "section 31 tax invoice hsn sac code rule 86b 1 percent cash payment electronic credit ledger 50 lakh",
        "ay": "FY 2024-25 / 2025-26",
        "body_text": (
            "Section 31 of the CGST Act, 2017 requires every registered supplier to issue a tax invoice showing supplier GSTIN, HSN/SAC code, "
            "taxable value, and CGST, SGST, or IGST breakup. Under Rule 86B of the CGST Rules, 2017, where taxable supply value exceeds "
            "Rs 50 lakh in a month, the registered person cannot use the electronic credit ledger to discharge more than 99 percent of "
            "output tax liability, mandating a minimum 1 percent payment in cash."
        )
    },
    {
        "doc_id": "DOC_10",
        "section_header": "CBIC Circular No. 186/18/2022-GST - Clarification on Entity-Based E-Invoicing Exemptions",
        "act_title": "CBIC Circulars, Ministry of Finance",
        "topic_tags": "cbic circular 186 18 2022 gst e-invoicing exemption entity based aggregate turnover gstr 1",
        "ay": "FY 2024-25 / 2025-26",
        "body_text": (
            "CBIC Circular No. 186/18/2022-GST dated 27 December 2022 clarifies that the exemption from mandatory e-invoicing under "
            "Notification No. 13/2020-Central Tax applies to the entity as a whole (such as banking companies, financial institutions, "
            "and Goods Transport Agencies) and is not restricted to specific nature of transactions carried out by such exempted entities."
        )
    },
    {
        "doc_id": "DOC_11",
        "section_header": "Supreme Court Judgment - Chief Commissioner of CGST vs. M/s Safari Retreats Pvt. Ltd. (Section 17(5)(d) Functionality Test)",
        "act_title": "Supreme Court of India Precedents (2024)",
        "topic_tags": "safari retreats supreme court section 17 5 d immovable property construction mall commercial lease functionality test plant",
        "ay": "FY 2024-25",
        "body_text": (
            "In Chief Commissioner of CGST v. M/s Safari Retreats Private Ltd. (Civil Appeal No. 2948 of 2023, decided October 3, 2024), "
            "the Supreme Court of India held that the expression 'plant or machinery' in Section 17(5)(d) differs from 'plant and machinery'. "
            "Whether a commercial building or shopping mall constructed for leasing qualifies as a 'plant' eligible for Input Tax Credit "
            "must be determined by applying the functionality test on a case-by-case factual basis."
        )
    },
    {
        "doc_id": "DOC_12",
        "section_header": "Supreme Court Judgment - Union of India vs. Bharti Airtel Ltd. (Form GSTR-3B Rectification Rules)",
        "act_title": "Supreme Court of India Precedents (2021)",
        "topic_tags": "bharti airtel supreme court gstr 3b rectification error correction circular 26 26 2017 section 39",
        "ay": "FY 2024-25",
        "body_text": (
            "In Union of India v. Bharti Airtel Ltd., (2022) 4 SCC 328, the Supreme Court of India ruled that a registered taxpayer "
            "cannot unilaterally revise Form GSTR-3B for an earlier tax period to claim omitted Input Tax Credit, but must instead follow "
            "the statutory rectification mechanism in the subsequent period's return within the statutory time limit under Section 39(9)."
        )
    }
]

# 2. THE 25 BENCHMARK QUERIES (15 Formal Statutory + 10 Noisy Colloquial)
QUERIES = [
    # --- SUBSET A: 15 Formal Statutory Queries ---
    ("F01", "formal", "DOC_01", "What are the default income tax slabs and standard deduction under Section 115BAC?"),
    ("F02", "formal", "DOC_02", "What is the statutory tax rebate limit and marginal relief under Section 87A?"),
    ("F03", "formal", "DOC_03", "Are PPF and EPF deductions under Section 80C allowed in the Old Tax Regime?"),
    ("F04", "formal", "DOC_04", "What is the maximum deduction for senior citizen health insurance premiums under Section 80D?"),
    ("F05", "formal", "DOC_05", "How is housing loan interest under Section 24(b) and HRA exemption under Section 10(13A) calculated?"),
    ("F06", "formal", "DOC_06", "What are the revised STCG Section 111A and LTCG Section 112A capital gains rates in Finance Act 2024?"),
    ("F07", "formal", "DOC_06", "What are the presumptive taxation profit rates under Section 44ADA and Section 44AD?"),
    ("F08", "formal", "DOC_07", "What are the four cumulative eligibility conditions for claiming ITC under Section 16(2) of CGST Act?"),
    ("F09", "formal", "DOC_08", "Which motor vehicles and catering expenses have blocked Input Tax Credit under Section 17(5)?"),
    ("F10", "formal", "DOC_08", "Is Input Tax Credit blocked on free samples and corporate gifts under Section 17(5)(h)?"),
    ("F11", "formal", "DOC_09", "What are the mandatory tax invoice particulars under Section 31 of the CGST Act?"),
    ("F12", "formal", "DOC_09", "When does Rule 86B require a 1 percent minimum cash payment of output GST liability?"),
    ("F13", "formal", "DOC_10", "Does CBIC Circular 186/18/2022-GST apply e-invoicing exemptions on an entity basis?"),
    ("F14", "formal", "DOC_11", "How did the Supreme Court interpret the functionality test under Section 17(5)(d) in Safari Retreats?"),
    ("F15", "formal", "DOC_12", "What did the Supreme Court hold regarding Form GSTR-3B error rectification in Bharti Airtel?"),

    # --- SUBSET B: 10 Noisy Colloquial User Queries ---
    ("C01", "colloquial", "DOC_08", "can i claim gst back on food bill for office client restaurant dinner"),
    ("C02", "colloquial", "DOC_02", "do i pay zero income tax if my salary is 7 lakh with rebate in new regime"),
    ("C03", "colloquial", "DOC_08", "bought a company car suv for director is gst input credit blocked"),
    ("C04", "colloquial", "DOC_05", "living in rented house in metro city how much hra rent allowance is tax free"),
    ("C05", "colloquial", "DOC_06", "sold stocks in share market what is long term capital gain tax above 1.25 lakh"),
    ("C06", "colloquial", "DOC_07", "supplier did not file gstr 2b return can i still take gst input credit on invoice"),
    ("C07", "colloquial", "DOC_11", "built a shopping mall for commercial lease can we claim gst credit on construction plant"),
    ("C08", "colloquial", "DOC_03", "put 1.5 lakh in provident fund ppf can i deduct it in default new tax slab"),
    ("C09", "colloquial", "DOC_12", "made a mistake in old month gstr3b filing how to fix past return numbers"),
    ("C10", "colloquial", "DOC_09", "monthly turnover crossed 50 lakh do we have to pay 1 percent gst in cash"),
]

STOPWORDS = {
    "what", "are", "the", "and", "under", "is", "for", "in", "of", "how", "did", "does",
    "to", "on", "an", "can", "i", "my", "if", "with", "do", "a", "we", "it", "by", "or"
}

def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]

def setup_sqlite():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE VIRTUAL TABLE docs_fts USING fts5(doc_id, section_header, act_title, topic_tags, body_text, tokenize='unicode61')")
    for d in CORPUS_DOCS:
        conn.execute("INSERT INTO docs_fts VALUES (?, ?, ?, ?, ?)",
                     (d["doc_id"], d["section_header"], d["act_title"], d["topic_tags"], d["body_text"]))
    return conn

def retrieve_finai_weighted(conn, query: str) -> list[str]:
    """Equation (1): S_chunk(c, q) = N_body(c, q) + 2.0 * N_header(c, q) + 1.5 * N_tag(c, q)"""
    q_tokens = tokenize(query)
    rows = conn.execute("SELECT doc_id, section_header, topic_tags, body_text FROM docs_fts").fetchall()
    scored = []
    for doc_id, hdr, tags, body in rows:
        hdr_l = hdr.lower()
        tags_l = tags.lower()
        body_l = body.lower()
        n_body = sum(body_l.count(tok) for tok in q_tokens)
        n_hdr = sum(hdr_l.count(tok) for tok in q_tokens)
        n_tag = sum(tags_l.count(tok) for tok in q_tokens)
        score = n_body + 2.0 * n_hdr + 1.5 * n_tag
        scored.append((score, doc_id))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [doc_id for _, doc_id in scored]

def retrieve_unweighted_body(conn, query: str) -> list[str]:
    """Baseline 1: Unweighted body-only token match (w_header=0, w_tag=0)"""
    q_tokens = tokenize(query)
    rows = conn.execute("SELECT doc_id, body_text FROM docs_fts").fetchall()
    scored = []
    for doc_id, body in rows:
        body_l = body.lower()
        n_body = sum(body_l.count(tok) for tok in q_tokens)
        scored.append((n_body, doc_id))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [doc_id for _, doc_id in scored]

def retrieve_tfidf_cosine(query: str) -> list[str]:
    """Baseline 2: Sparse TF-IDF Cosine Similarity over body text"""
    N = len(CORPUS_DOCS)
    doc_tokens = {d["doc_id"]: tokenize(d["body_text"]) for d in CORPUS_DOCS}
    df = Counter()
    for toks in doc_tokens.values():
        for t in set(toks):
            df[t] += 1
    q_toks = tokenize(query)
    q_tf = Counter(q_toks)
    q_vec = {t: tf * math.log((N + 1) / (df[t] + 1)) for t, tf in q_tf.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored = []
    for d in CORPUS_DOCS:
        did = d["doc_id"]
        d_tf = Counter(doc_tokens[did])
        d_vec = {t: tf * math.log((N + 1) / (df[t] + 1)) for t, tf in d_tf.items()}
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        cos = dot / (q_norm * d_norm)
        scored.append((cos, did))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [did for _, did in scored]

def evaluate():
    conn = setup_sqlite()
    methods = {
        "Unweighted SQLite FTS5 (Body Only)": lambda q: retrieve_unweighted_body(conn, q),
        "Sparse TF-IDF Cosine Baseline": lambda q: retrieve_tfidf_cosine(q),
        "FinAI Weighted FTS5 (Eq. 1)": lambda q: retrieve_finai_weighted(conn, q),
    }

    for name, fn in methods.items():
        # Warm-up
        for _, _, _, q in QUERIES:
            fn(q)

        # Measure 100 repetitions
        timings_ms = []
        for _ in range(100):
            for _, _, _, q in QUERIES:
                t0 = time.perf_counter()
                fn(q)
                t1 = time.perf_counter()
                timings_ms.append((t1 - t0) * 1000.0)

        timings_ms.sort()
        mean_ms = sum(timings_ms) / len(timings_ms)
        median_ms = timings_ms[len(timings_ms) // 2]
        std_ms = math.sqrt(sum((x - mean_ms) ** 2 for x in timings_ms) / len(timings_ms))

        f_p1 = f_r3 = c_p1 = c_r3 = 0
        failures = []
        for qid, qtype, target, q in QUERIES:
            ranked = fn(q)
            p1_hit = (ranked[0] == target)
            r3_hit = (target in ranked[:3])
            if qtype == "formal":
                f_p1 += int(p1_hit)
                f_r3 += int(r3_hit)
            else:
                c_p1 += int(p1_hit)
                c_r3 += int(r3_hit)
            if not p1_hit:
                failures.append((qid, qtype, target, ranked[0]))

        tot_p1 = f_p1 + c_p1
        tot_r3 = f_r3 + c_r3
        print(f"=== {name} ===")
        print(f"  Formal (n=15):     P@1 = {f_p1}/15 ({f_p1/15*100:.1f}%), R@3 = {f_r3}/15 ({f_r3/15*100:.1f}%)")
        print(f"  Colloquial (n=10): P@1 = {c_p1}/10 ({c_p1/10*100:.1f}%), R@3 = {c_r3}/10 ({c_r3/10*100:.1f}%)")
        print(f"  Overall (n=25):    P@1 = {tot_p1}/25 ({tot_p1/25*100:.1f}%), R@3 = {tot_r3}/25 ({tot_r3/25*100:.1f}%)")
        print(f"  Latency (2500 runs): mean={mean_ms:.3f} ms, median={median_ms:.3f} ms, std={std_ms:.3f} ms, min={timings_ms[0]:.3f} ms, max={timings_ms[-1]:.3f} ms")
        print(f"  Top-1 Misses: {failures}\n")

if __name__ == "__main__":
    evaluate()
