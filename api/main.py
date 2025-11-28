from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import pandas as pd
import numpy as np
from io import BytesIO, StringIO
from datetime import timedelta
import traceback

# optional Prophet
try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except Exception:
    PROPHET_AVAILABLE = False

app = FastAPI(title="Sales Forecast API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PredictResponseItem(BaseModel):
    date: str
    prediction: float

def read_csv_bytes(contents: bytes) -> pd.DataFrame:
    try:
        return pd.read_csv(BytesIO(contents))
    except Exception:
        return pd.read_csv(StringIO(contents.decode('utf-8')))

def simple_forecast(df: pd.DataFrame, periods: int):
    tmp = df.copy().sort_values('date')
    tmp['idx'] = np.arange(len(tmp))
    if len(tmp) < 2:
        # fallback constant prediction
        last = float(tmp['sales'].iloc[-1]) if len(tmp)>0 else 0.0
        future_dates = [tmp['date'].iloc[-1] + timedelta(days=i) for i in range(1, periods+1)] if len(tmp)>0 else [pd.Timestamp.today()+timedelta(days=i) for i in range(1,periods+1)]
        return pd.DataFrame({"date": future_dates, "prediction": [last]*periods})
    coefs = np.polyfit(tmp['idx'], tmp['sales'].values, 1)
    def trend(k): return coefs[0]*k + coefs[1]
    tmp['weekday'] = tmp['date'].dt.weekday
    dow_mean = tmp.groupby('weekday')['sales'].mean().to_dict()
    last_idx = tmp['idx'].iloc[-1]
    future_dates = [tmp['date'].iloc[-1] + timedelta(days=i) for i in range(1, periods+1)]
    preds = []
    for i, d in enumerate(future_dates, 1):
        k = last_idx + i
        seasonal = dow_mean.get(d.weekday(), tmp['sales'].mean())
        p = 0.7 * trend(k) + 0.3 * seasonal
        preds.append(max(0.0, float(p)))
    out = pd.DataFrame({"date": future_dates, "prediction": preds})
    return out

def prophet_forecast(df: pd.DataFrame, periods: int):
    df2 = df.rename(columns={"date":"ds","sales":"y"})[["ds","y"]]
    m = Prophet()
    m.fit(df2)
    future = m.make_future_dataframe(periods=periods)
    f = m.predict(future)
    out = f[['ds','yhat']].rename(columns={'ds':'date','yhat':'prediction'})
    return out

@app.post("/predict", response_model=List[PredictResponseItem])
async def predict(periods: Optional[int] = Form(30), file: Optional[UploadFile] = File(None)):
    try:
        if file is None:
            return []
        contents = await file.read()
        df = read_csv_bytes(contents)
        if 'date' not in df.columns or 'sales' not in df.columns:
            return []
        df['date'] = pd.to_datetime(df['date'])
        df['sales'] = pd.to_numeric(df['sales'], errors='coerce').fillna(0.0)
        if PROPHET_AVAILABLE and int(periods)>0:
            try:
                out = prophet_forecast(df[['date','sales']], int(periods))
            except Exception:
                out = simple_forecast(df[['date','sales']], int(periods))
        else:
            out = simple_forecast(df[['date','sales']], int(periods))
        out['date'] = pd.to_datetime(out['date']).dt.strftime("%Y-%m-%d")
        return out.to_dict(orient='records')
    except Exception:
        traceback.print_exc()
        return []

@app.get("/health")
async def health():
    return {"status":"ok", "prophet": PROPHET_AVAILABLE}
