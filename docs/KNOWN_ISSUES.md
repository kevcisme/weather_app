# Known issues

Found by reading the code on 2026-12-23. Nothing was checked against the running Pi or the S3 bucket.

## 1. The 24-hour forecast covers about 6 hours

- **Where:** `models/daily_predictions.py` (`generate_predictions`), `models/backfill_predictions.py`, `models/lstm_pytorch.ipynb`
- **Problem:** The LSTM was trained on raw readings, which are about 15 minutes apart. Each prediction step is therefore about 15 minutes, but the scripts label each step as one hour. The 24 steps cover about 6 hours and are drawn as 24.
- **Fix:** Average readings to hourly, retrain on that, and apply the same averaging before inference. Retrain on all available history; the current model saw one week (2025-10-11 to 2025-10-18).
- **Also:** Predictions already in `gold/` have the wrong timestamps.

## 2. Fake readings can be stored as real ones

- **Where:** `backend/src/weather/hat.py` (`get_sense`), `backend/src/weather/api.py` (`upload_loop`)
- **Problem:** If the Sense HAT fails to initialize, the code falls back to an emulator or random values. The upload loop stores them with nothing to mark them. Running the backend on a dev machine with AWS credentials does the same.
- **Fix:** Fail loudly in production, and allow the mock only through an explicit setting. Record the source on every reading.
- **Also:** Check existing data for mock readings before importing or training on it.

## 3. Pressure trend is usually blank

- **Where:** `backend/src/weather/collector.py` (`create_silver_reading`)
- **Problem:** The trend is calculated once every 6 hours. Readings in between are saved with null trends and the label `calculating`, which the dashboard treats as no data.
- **Fix:** Calculate it for every reading, or at query time.

## 4. "Today" is a UTC day

- **Where:** `backend/src/weather/api.py` (`get_latest`), `backend/src/weather/collector.py` (`create_silver_reading`)
- **Problem:** Daily high, low and averages reset at midnight UTC, which is 2 PM in Hawaii.
- **Fix:** Keep storing UTC, but compute day boundaries in a configured station timezone (`Pacific/Honolulu`, if the station is in Manoa).

## 5. Model changes do not auto-deploy

- **Where:** `scripts/deploy/config/weather-predictions.service`, `.github/workflows/deploy.yml`
- **Problem:** The prediction job runs from `/home/pi/apps/weather_app`. GitHub Actions deploys to the runner workspace under `/home/pi/actions-runner/_work/`, so the job keeps using the old copy.
- **Fix:** Run the job from whatever the pipeline deploys.

## 6. Deploy workflows overlap

- **Where:** `.github/workflows/deploy.yml`, `deploy-backend.yml`, `deploy-frontend.yml`
- **Problem:** A push to `master` that touches `backend/` or `frontend/` triggers both the general workflow and the specific one, so the same service is deployed and restarted twice.
- **Fix:** Keep one workflow per component, or only the general one.

## 7. S3 reads are slow

- **Where:** `backend/src/weather/s3.py`, `backend/src/weather/api.py` (`get_latest`)
- **Problem:** Each reading is its own S3 object, fetched one at a time. `/latest` downloads roughly 100-200 objects per call, and every open tab calls it once a minute. A 7-day history is about 700 objects.
- **Fix:** Serve reads from a database.
