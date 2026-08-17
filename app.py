from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from simulator import ThermostatSimulator
import os

app = FastAPI(title="ThermoSense AI")

# Ensure static and templates directory exist or just serve index.html directly
@app.get("/", response_class=HTMLResponse)
async def get_dashboard():
    with open("index.html", "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content, status_code=200)

@app.post("/api/simulate")
async def run_simulation(request: Request):
    # Optional parameters can be passed in the JSON body to tune the simulator
    data = {}
    try:
        data = await request.json()
    except:
        pass
        
    R = float(data.get('R', 3.5))
    C = float(data.get('C', 14.0))
    Q_hvac_max = float(data.get('Q_hvac_max', 7.0))
    
    sim = ThermostatSimulator(R=R, C=C, Q_hvac_max=Q_hvac_max)
    result = sim.run_simulation()
    
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
