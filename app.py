import streamlit as st
import pandas as pd
import os, json
from datetime import date, datetime
import matplotlib.pyplot as plt

# -------------------------------
# Paths
# -------------------------------
os.makedirs("data", exist_ok=True)
CONFIG_FILE = "data/config.json"
DATA_FILE = "data/bets.csv"

# -------------------------------
# Helpers
# -------------------------------
def american_to_decimal(odds):
    odds = float(odds)
    if odds > 0:
        return 1 + (odds / 100)
    else:
        return 1 + (100 / abs(odds))

def calculate_hold(fav_odds, dog_odds):
    fav_dec = american_to_decimal(fav_odds)
    dog_dec = american_to_decimal(dog_odds)
    inv_sum = (1/fav_dec) + (1/dog_dec)
    return (inv_sum - 1) / inv_sum if inv_sum > 0 else 0

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            raw = json.load(f)
        return {str(k): v for k,v in raw.items()}
    return None

def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump({str(k): v for k,v in cfg.items()}, f)

def load_bets():
    if os.path.exists(DATA_FILE) and os.path.getsize(DATA_FILE) > 0:
        try:
            df = pd.read_csv(DATA_FILE, parse_dates=["event_date"])
            return df
        except Exception:
            pass
    return pd.DataFrame(columns=[
        "event_date","fav_odds","dog_odds",
        "fav_stake","dog_stake","fav_book","dog_book","outcome"
    ])

def save_bets(df):
    df.to_csv(DATA_FILE, index=False)

# -------------------------------
# Config setup
# -------------------------------
config = load_config()
if config is None:
    st.title("🎯 Setup Your Books")
    cfg = {}
    for i in range(1,4):
        name = st.text_input(f"Enter name for Book {i}", f"Book {i}")
        rollover = st.number_input(f"Enter rollover requirement for {name}", min_value=0, step=1000, key=f"roll_{i}")
        cfg[str(i)] = {"name": name, "rollover": rollover}
    if st.button("Save Setup"):
        save_config(cfg)
        st.success("Configuration saved. Restart the app.")
        st.stop()
else:
    st.title("📊 Multi‑Book Rollover Tracker")

# -------------------------------
# Load bets
# -------------------------------
df = load_bets()

# -------------------------------
# Input form
# -------------------------------
st.header("➕ Add New Bet")
with st.form("bet_form"):
    bet_date = st.date_input("Event Date", value=date.today())
    fav_odds = st.number_input("Favorite Odds (American)", step=5)
    dog_odds = st.number_input("Underdog Odds (American)", step=5)
    fav_stake = st.number_input("Favorite Stake", min_value=0.0, step=1.0)
    dog_stake = st.number_input("Underdog Stake", min_value=0.0, step=1.0)
    fav_book = st.selectbox("Favorite Book", [config[str(i)]["name"] for i in [1,2,3]])
    dog_book = st.selectbox("Underdog Book", [config[str(i)]["name"] for i in [1,2,3]])
    outcome = st.selectbox("Outcome", ["Pending","Favorite Win","Underdog Win"])
    submitted = st.form_submit_button("Add Bet")

    if submitted:
        new_entry = pd.DataFrame({
            "event_date":[pd.to_datetime(bet_date)],
            "fav_odds":[fav_odds],
            "dog_odds":[dog_odds],
            "fav_stake":[fav_stake],
            "dog_stake":[dog_stake],
            "fav_book":[fav_book],
            "dog_book":[dog_book],
            "outcome":[outcome]
        })
        df = pd.concat([df,new_entry],ignore_index=True)
        save_bets(df)
        st.success("Bet added!")

# -------------------------------
# Resolve expired pending bets
# -------------------------------
today = pd.to_datetime(date.today())
expired = df[(df["outcome"]=="Pending") & (df["event_date"]<today)]
if not expired.empty:
    st.warning("⚠️ Pending bets past event date:")
    for idx,row in expired.iterrows():
        choice = st.radio(f"Resolve bet on {row['event_date'].date()} ({row['fav_book']} vs {row['dog_book']})",
                          ["Favorite Win","Underdog Win"], key=f"resolve_{idx}")
        if st.button(f"Save Outcome {idx}"):
            df.at[idx,"outcome"]=choice
            save_bets(df)
            st.success("Outcome updated.")

# -------------------------------
# Calculations
# -------------------------------
if not df.empty:
    df["turnover"] = df["fav_stake"] + df["dog_stake"]
    df["hold"] = df.apply(lambda r: calculate_hold(r["fav_odds"],r["dog_odds"]),axis=1)
    df["expected_loss"] = df["turnover"] * df["hold"]

    # Progress per book (ignore Book 3)
    progress = {"1":0.0,"2":0.0}
    for idx,row in df.iterrows():
        for i in [1,2]:
            if row["fav_book"] == config[str(i)]["name"]:
                progress[str(i)] += row["fav_stake"]
            if row["dog_book"] == config[str(i)]["name"]:
                progress[str(i)] += row["dog_stake"]

    # Combined progress bar
    st.header("📈 Rollover Progress")
    total_rollover = config["1"]["rollover"] + config["2"]["rollover"]
    fig, ax = plt.subplots(figsize=(6,1.2))
    left = 0
    colors = ["skyblue","lightgreen"]
    for i,c in zip(["1","2"],colors):
        val = progress[i]
        ax.barh(0, val, left=left, color=c, label=f"{config[i]['name']} ({val:.0f}/{config[i]['rollover']})")
        left += val
    ax.set_xlim(0,total_rollover)
    ax.set_yticks([])
    ax.set_xticks([])
    ax.legend(loc="upper right")
    st.pyplot(fig)

    # Daily summary
    st.header("🗓️ Daily Summary")
    daily = df.groupby(df["event_date"].dt.date)[["turnover","expected_loss"]].sum().reset_index()
    st.dataframe(daily)

    # All bets
    st.header("📋 All Bets")
    st.dataframe(df)
