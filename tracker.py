from datetime import date

import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

COLUMNS = ["date", "category", "amount", "payment", "note"]
CATEGORIES = ["Food", "Travel", "Study", "Entertainment", "Rent", "Other"]
PAYMENTS = ["Cash", "UPI", "Card"]
DEFAULT_BUDGET = {
    "Food": 3000,
    "Travel": 1000,
    "Study": 2000,
    "Entertainment": 1000,
    "Rent": 5000,
    "Other": 1500,
}

st.set_page_config(page_title="Expense Tracker", page_icon="💰", layout="wide")


def empty_df():
    return pd.DataFrame({
        "date": pd.to_datetime([]),
        "category": pd.Series([], dtype="object"),
        "amount": pd.Series([], dtype="float"),
        "payment": pd.Series([], dtype="object"),
        "note": pd.Series([], dtype="object"),
    })


def clean(df):
    df = df[COLUMNS].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["payment"] = df["payment"].replace({"Upi": "UPI"})
    df["note"] = df["note"].fillna("").astype(str)
    return df.dropna(subset=["date", "amount"]).reset_index(drop=True)


def load_default():
    try:
        return clean(pd.read_csv("expense.csv"))
    except FileNotFoundError:
        return empty_df()


def draw_pie(ax, m):
    t = m.groupby("category")["amount"].sum()
    ax.pie(t.values, labels=t.index, autopct="%1.1f%%")
    ax.set_title("Spending by category")


def draw_bar(ax, m):
    t = m.groupby("category")["amount"].sum().sort_values(ascending=False)
    ax.bar(t.index, t.values, color="teal")
    for i, v in enumerate(t.values):
        ax.text(i, v, f"{v:.0f}", ha="center", va="bottom")
    ax.set_title("Total per category")
    ax.set_xlabel("Category")
    ax.set_ylabel("Amount (Rs)")
    ax.tick_params(axis="x", rotation=30)


def draw_line(ax, m):
    d = m.groupby("date")["amount"].sum()
    ax.plot(d.index, d.values, marker="o", color="green")
    ax.set_title("Daily spending")
    ax.set_xlabel("Date")
    ax.set_ylabel("Amount (Rs)")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(True)


def draw_top5(ax, m):
    top = m.nlargest(5, "amount")
    labels = top["category"] + ": " + top["note"]
    ax.barh(labels, top["amount"], color="orange")
    ax.invert_yaxis()
    ax.set_title("Top 5 expenses")
    ax.set_xlabel("Amount (Rs)")


def show_chart(draw, m):
    fig, ax = plt.subplots(figsize=(6, 4))
    draw(ax, m)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def dashboard_page(df):
    st.title("Dashboard")
    if df.empty:
        st.info("No expenses yet. Add one from the sidebar or upload a CSV.")
        return
    months = sorted(df["date"].dt.to_period("M").unique(), reverse=True)
    month = st.selectbox("Month", months, format_func=lambda p: p.strftime("%B %Y"))
    m = df[df["date"].dt.to_period("M") == month]
    total = m["amount"].sum()
    today_period = pd.Period(date.today(), "M")
    days = date.today().day if month == today_period else month.days_in_month
    by_cat = m.groupby("category")["amount"].sum().sort_values(ascending=False)
    biggest = m.loc[m["amount"].idxmax()]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total spent", f"Rs {total:,.0f}")
    c2.metric("Daily average", f"Rs {total / days:,.0f}")
    c3.metric("Top category", by_cat.index[0], f"{by_cat.iloc[0] / total * 100:.0f}% of spending", delta_color="off")
    c4.metric("Biggest expense", f"Rs {biggest['amount']:,.0f}", biggest["note"] or biggest["category"], delta_color="off")

    st.subheader("Budget check")
    alert = False
    for cat, limit in st.session_state.budget.items():
        spent = by_cat.get(cat, 0)
        pct = spent / limit * 100 if limit else 0
        if pct >= 100:
            st.error(f"{cat}: over budget (Rs {spent:,.0f} of Rs {limit:,.0f})")
            alert = True
        elif pct >= 80:
            st.warning(f"{cat}: {pct:.0f}% of budget used (Rs {spent:,.0f} of Rs {limit:,.0f})")
            alert = True
    if not alert:
        st.success("All categories are within budget.")

    left, right = st.columns(2)
    with left:
        show_chart(draw_pie, m)
        show_chart(draw_line, m)
    with right:
        show_chart(draw_bar, m)
        show_chart(draw_top5, m)

    prev = df[df["date"].dt.to_period("M") == month - 1]
    if not prev.empty:
        st.subheader(f"{month.strftime('%B %Y')} vs {(month - 1).strftime('%B %Y')}")
        table = pd.DataFrame({
            "Last month": prev.groupby("category")["amount"].sum(),
            "This month": by_cat,
        }).fillna(0)
        table["Change %"] = ((table["This month"] - table["Last month"]) / table["Last month"] * 100).round(1)
        st.dataframe(table.replace(float("inf"), float("nan")), width="stretch")


def add_page():
    st.title("Add expense")
    with st.form("add_expense", clear_on_submit=True):
        d = st.date_input("Date", date.today())
        amount = st.number_input("Amount (Rs)", min_value=0.0, step=10.0)
        category = st.selectbox("Category", CATEGORIES)
        payment = st.selectbox("Payment", PAYMENTS)
        note = st.text_input("Note")
        submitted = st.form_submit_button("Save expense")
    if submitted:
        if amount <= 0:
            st.error("Amount must be greater than 0.")
        else:
            row = pd.DataFrame([{
                "date": pd.Timestamp(d),
                "category": category,
                "amount": float(amount),
                "payment": payment,
                "note": note.strip(),
            }])
            st.session_state.df = pd.concat([st.session_state.df, row], ignore_index=True)
            st.success("Saved!")


def data_page(df):
    st.title("Data and budget")
    st.caption("Your data stays in this browser session only. Download the CSV to keep it.")
    st.dataframe(df.sort_values("date", ascending=False), width="stretch")
    st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"), "expense.csv", "text/csv")
    st.subheader("Monthly budget (Rs)")
    cols = st.columns(3)
    for i, cat in enumerate(CATEGORIES):
        st.session_state.budget[cat] = cols[i % 3].number_input(
            cat, min_value=0, value=int(st.session_state.budget[cat]), step=100, key=f"budget_{cat}"
        )


if "df" not in st.session_state:
    st.session_state.df = load_default()
if "budget" not in st.session_state:
    st.session_state.budget = DEFAULT_BUDGET.copy()

st.sidebar.title("Expense Tracker")
page = st.sidebar.radio("Go to", ["Dashboard", "Add expense", "Data and budget"])
uploaded = st.sidebar.file_uploader("Upload your own CSV", type="csv")
if uploaded is not None and st.session_state.get("uploaded_name") != uploaded.name:
    new = pd.read_csv(uploaded)
    if set(COLUMNS).issubset(new.columns):
        st.session_state.df = clean(new)
        st.session_state.uploaded_name = uploaded.name
    else:
        st.sidebar.error("CSV needs columns: " + ", ".join(COLUMNS))

if page == "Dashboard":
    dashboard_page(st.session_state.df)
elif page == "Add expense":
    add_page()
else:
    data_page(st.session_state.df)