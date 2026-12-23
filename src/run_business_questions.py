from pathlib import Path
import json

import duckdb
import pandas as pd


RESULTS = {
    "Q1": "v_q01_answer",
    "Q2": "v_q02_answer",
    "Q3": "v_q03_answer",
    "Q4": "v_q04_answer",
    "Q5": "v_q05_answer",
    "Q6": "v_q06_answer",
    "Q7": "v_q07_answer",
    "Q8": "v_q08_answer",
    "Q9": "v_q09_answer",
    "Q10": "v_q10_answer",
    "Q11": "v_q11_answer",
    "Q12": "v_q12_answer"
}


def main():
    root = Path(__file__).resolve().parents[1]

    database_path = (
        root / "data" / "processed" / "zippto_analytics.duckdb"
    )

    sql_path = root / "sql" / "02_business_questions.sql"

    output_dir = root / "reports" / "business_answers"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not database_path.is_file():
        raise FileNotFoundError(database_path)

    if not sql_path.is_file():
        raise FileNotFoundError(sql_path)

    connection = duckdb.connect(str(database_path))

    answer_rows = []

    try:
        connection.execute("SET TimeZone = 'Asia/Kolkata'")
        connection.execute(sql_path.read_text(encoding="utf-8"))

        for question, view in RESULTS.items():
            result = connection.execute(
                f"SELECT * FROM {view}"
            ).fetchdf()

            print(f"\n{'=' * 60}")
            print(f"{question}")
            print(f"{'=' * 60}")
            print(result.to_string(index=False))

            result.to_csv(
                output_dir / f"{question.lower()}_answer.csv",
                index=False
            )

            answer_rows.append({
                "question": question,
                "sql_view": view,
                "answer": json.dumps(
                    result.to_dict(orient="records"),
                    default=str
                )
            })

        pd.DataFrame(answer_rows).to_csv(
            output_dir / "answer_table.csv",
            index=False
        )

        print("\nAll 12 business answer views executed successfully.")
        print(f"Results saved to: {output_dir}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()