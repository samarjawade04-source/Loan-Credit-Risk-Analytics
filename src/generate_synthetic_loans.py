"""Generate original teaching records without reading any loan data."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import random
from pathlib import Path

from clean_data import SELECTED_SOURCE_COLS

SEED = 202603


def build_rows() -> list[dict[str, str]]:
    generator = random.Random(SEED)
    rows = []
    for index in range(24):
        amount = generator.randrange(12, 101) * 250
        term = (36, 60)[index % 2]
        grade = generator.choice("ABCDE")
        rate = 650 + "ABCDE".index(grade) * 225
        status = ("Fully Paid", "Charged Off", "Current")[index % 3]
        principal = {"Fully Paid": amount, "Charged Off": amount // 2, "Current": amount // 4}[status]
        interest = amount // 10
        recovery = 300 if status == "Charged Off" else 0
        year = {36: (2014, 2015, 2016), 60: (2012, 2013, 2014)}[term][(index // 2) % 3]
        rows.append({
            "id": str(990_000_000 + index),
            "loan_amnt": f"{amount}.00",
            "funded_amnt": f"{amount}.00",
            "funded_amnt_inv": f"{amount}.00",
            "term": f"{term} months",
            "int_rate": f"{rate // 100}.{rate % 100:02}",
            "installment": str(amount // term),
            "grade": grade,
            "sub_grade": f"{grade}{generator.randrange(1, 6)}",
            "emp_length": generator.choice(("1 year", "3 years", "10+ years")),
            "home_ownership": generator.choice(("RENT", "OWN", "MORTGAGE")),
            "annual_inc": str(generator.randrange(24, 101) * 1000),
            "verification_status": generator.choice(("Verified", "Not Verified")),
            "issue_d": f"{'Sep' if index < 12 else 'Oct'}-{year}",
            "loan_status": status,
            "purpose": generator.choice(("debt_consolidation", "credit_card", "home_improvement")),
            "addr_state": generator.choice(("CA", "IL", "NC")),
            "dti": str(generator.randrange(6, 39)),
            "delinq_2yrs": "0",
            "earliest_cr_line": "Feb-2006",
            "fico_range_low": "690",
            "fico_range_high": "694",
            "inq_last_6mths": "1",
            "open_acc": "5",
            "pub_rec": "0",
            "revol_bal": str(amount // 3),
            "revol_util": "24.50",
            "total_acc": "12",
            "initial_list_status": "w",
            "application_type": "Individual",
            "out_prncp": str(amount - principal if status == "Current" else 0),
            "total_pymnt": str(principal + interest + recovery),
            "total_rec_prncp": str(principal),
            "total_rec_int": str(interest),
            "total_rec_late_fee": "0",
            "recoveries": str(recovery),
            "collection_recovery_fee": "25" if recovery else "0",
            "last_pymnt_d": "Mar-2019",
            "next_pymnt_d": "Apr-2019" if status == "Current" else "",
            "last_credit_pull_d": "Mar-2019",
        })

    rows[0].update(annual_inc="", emp_length="")
    rows[2].update(dti="999")
    rows[3].update(dti="-1", last_credit_pull_d="Aug-2010")
    loan = rows[1]
    principal = int(loan["funded_amnt"].split(".")[0]) - 50
    loan.update(
        total_rec_prncp=str(principal),
        total_pymnt=str(principal + int(loan["total_rec_int"]) + int(loan["recoveries"])),
    )
    rows.extend([
        {"id": "Total amount funded in policy code 1: 12345"},
        {"id": "Loans that do not meet the credit policy"},
    ])
    return rows


def write_dataset(output: Path) -> None:
    content = io.StringIO(newline="")
    writer = csv.DictWriter(content, fieldnames=SELECTED_SOURCE_COLS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(build_rows())
    payload = content.getvalue().encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.suffix == ".gz":
        with output.open("wb") as handle, gzip.GzipFile(filename="", fileobj=handle, mode="wb", mtime=0) as archive:
            archive.write(payload)
    else:
        output.write_bytes(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Destination ending in .csv or .csv.gz")
    args = parser.parse_args()
    if not args.output.name.endswith((".csv", ".csv.gz")):
        parser.error("--output must end in .csv or .csv.gz")
    if args.output.exists():
        parser.error("--output already exists")
    write_dataset(args.output)


if __name__ == "__main__":
    main()
