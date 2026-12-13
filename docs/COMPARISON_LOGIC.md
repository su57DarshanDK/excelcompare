# EXCELCOMPARE — Comparison Logic Specification

This document defines the exact reconciliation semantics implemented across Phase 2+ so that changed records are never misclassified as missing.

---

## 1. Two-Stage Comparison Pipeline

### Stage A: Record Identification

Records across Workbook A (Baseline, e.g., November) and Workbook B (Target, e.g., December) are matched strictly by **identifier key**, independent of non-key attribute values.

1. **Single-Column Identification:**
   - User selects one column (e.g., `RC Number`).
2. **Multi-Column Composite Identification:**
   - User selects 2 or more columns (e.g., `Branch Code` + `Account Number`) joined deterministically with an unambiguous delimiter tuple.
3. **Column Mapping Between Differently Named Headers:**
   - Users can map differently named headers across periods (e.g., `RC_No` in November -> `Registration Number` in December) before key extraction and field comparison.
4. **Key Normalization & Quality Audits:**
   - Configurable whitespace trimming and case sensitivity.
   - **Blank / Invalid Identifiers:** Rows where any identifier component is empty/null are isolated into the Invalid Identifiers audit bucket prior to set matching.
   - **Duplicate Identifiers:** When an identifier key appears more than once in Workbook A or Workbook B, all colliding rows are flagged in the Duplicate Identifiers audit bucket to prevent ambiguous silent overwrites.

---

### Stage B: Set Classification & Field-Level Comparison

Once valid unique keys are indexed as `Map_A[key]` and `Map_B[key]`:

1. **Missing from Second Workbook (`key in A and key not in B`):**
   - Record existed in Period A and is absent in Period B.
2. **Newly Appearing in Second Workbook (`key in B and key not in A`):**
   - Record did not exist in Period A and appeared in Period B.
3. **Available in Both Workbooks (`key in A and key in B`):**
   - Record exists in both periods.
   - For each user-selected comparison field, compare `previous_value = A[mapped_field]` against `current_value = B[mapped_field]`.
   - Record any differing fields with both `previous_value` and `current_value`.
   - A matched record with 1 or more field changes is classified as **Available in Both (With Field Changes)** — **never** as Missing or New.

---

## 2. Canonical Example

| Period | RC Number (Identifier) | Owner | Address |
| :--- | :--- | :--- | :--- |
| **November (Baseline)** | `KA01AB1234` | `Rahul` | `Bangalore` |
| **December (Target)** | `KA01AB1234` | `Rahul Kumar` | `Bangalore` |

**Expected Engine Output:**
- **Record Presence:** Available in both workbooks (matched on `RC Number = KA01AB1234`).
- **Missing Status:** Not missing.
- **Changed Fields:** `Owner` changed (`previous: "Rahul"`, `current: "Rahul Kumar"`).
- **Unchanged Fields:** `Address` unchanged (`"Bangalore"`).
