from amv_toolkit import run_validation

results = run_validation(
    "data/sample_hplc_data.xlsx",
    "outputs/validation_report.xlsx"
)
print("Pass/Fail:", results["pass"])
print("Files:", results["paths"])