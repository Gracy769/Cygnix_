import math

class ThermostatSimulator:
    def __init__(self, R=3.5, C=14.0, Q_hvac_max=7.0, COP=3.0, Q_internal_base=0.2, Q_occupancy=0.3):
        """
        R: Thermal resistance of the building envelope (K/kW)
        C: Thermal capacitance of the building (kWh/K)
        Q_hvac_max: Max thermal cooling power of the HVAC system (kW)
        COP: Coefficient of Performance of the AC unit
        Q_internal_base: Baseload internal heat gain (kW)
        Q_occupancy: Heat gain per occupant (kW)
        """
        self.R = R
        self.C = C
        self.Q_hvac_max = Q_hvac_max
        self.COP = COP
        self.Q_internal_base = Q_internal_base
        self.Q_occupancy = Q_occupancy

    def get_outdoor_temp(self, hour):
        # Sine wave peaking at 3 PM (38°C) and minimum at 3 AM (26°C)
        return 32.0 + 6.0 * math.sin((hour - 9.0) * 2 * math.pi / 24.0)

    def get_occupancy(self, hour):
        # Commercial building profile: Occupied from 8 AM to 8 PM
        return 1 if 8.0 <= hour <= 20.0 else 0

    def get_tariff(self, hour):
        # Time-of-Use (ToU) electricity tariff (INR/kWh)
        # Peak: 6 AM-10 AM and 6 PM-10 PM (10.0 INR)
        # Off-Peak: 10 PM-6 AM (5.0 INR)
        # Standard: 10 AM-6 PM (7.5 INR)
        if (6.0 <= hour < 10.0) or (18.0 <= hour < 22.0):
            return 10.0
        elif (22.0 <= hour) or (hour < 6.0):
            return 5.0
        else:
            return 7.5

    def run_simulation(self):
        dt = 5.0 / 60.0  # 5-minute steps
        total_steps = int(24.0 / dt)
        
        # Initial states
        t_in_reactive = 24.0
        t_in_predictive = 24.0
        
        # Data containers
        reactive_t_in = []
        predictive_t_in = []
        reactive_draw = []
        predictive_draw = []
        reactive_setpoint = []
        predictive_setpoint = []
        tariffs = []
        occupancies = []
        times = []
        outdoor_temps = []
        
        cum_energy_r = 0.0
        cum_cost_r = 0.0
        cum_energy_p = 0.0
        cum_cost_p = 0.0
        
        for step in range(total_steps):
            hour = step * dt
            times.append(hour)
            
            t_out = self.get_outdoor_temp(hour)
            outdoor_temps.append(t_out)
            
            occ = self.get_occupancy(hour)
            occupancies.append(occ)
            
            tariff = self.get_tariff(hour)
            tariffs.append(tariff)
            
            # ---------------------------------------------------------
            # 1. REACTIVE CONTROL (Baseline)
            # Conventional thermostat set to 23.0°C continuously, ignoring occupancy
            # ---------------------------------------------------------
            sp_r = 23.0
            hyst = 0.5
            
            hvac_on_r = False
            if step > 0 and reactive_draw[-1] > 0:
                hvac_on_r = True
                
            if t_in_reactive > (sp_r + hyst):
                hvac_on_r = True
            elif t_in_reactive < (sp_r - hyst):
                hvac_on_r = False
                
            q_hvac_r = self.Q_hvac_max if hvac_on_r else 0.0
            elec_r = q_hvac_r / self.COP
            q_int_r = self.Q_internal_base + (occ * self.Q_occupancy)
            
            # RC Model Temperature Update
            dT_r = ((t_out - t_in_reactive)/self.R - q_hvac_r + q_int_r) * dt / self.C
            t_in_reactive += dT_r
            
            cum_energy_r += elec_r * dt
            cum_cost_r += elec_r * dt * tariff
            reactive_t_in.append(t_in_reactive)
            reactive_draw.append(elec_r)
            reactive_setpoint.append(sp_r)
            
            # ---------------------------------------------------------
            # 2. PREDICTIVE CONTROL (ThermoSense AI Brain)
            # Forecasts tariffs and occupancy to adjust setpoint dynamically
            # ---------------------------------------------------------
            upcoming_occupied_peak = False
            lookahead_steps = int(3.0 / dt) # 3-hour lookahead
            for k in range(1, lookahead_steps + 1):
                f_hour = ((step + k) * dt) % 24.0
                f_occ = self.get_occupancy(f_hour)
                f_tariff = self.get_tariff(f_hour)
                if f_tariff == 10.0 and f_occ == 1:
                    upcoming_occupied_peak = True
                    break
                    
            if occ:
                if tariff == 10.0:
                    # Peak pricing during occupied hours: let it float to the upper comfort band (24.2°C)
                    sp_p = 24.2
                else:
                    # Normal occupied setpoint
                    sp_p = 23.0
            else:
                if upcoming_occupied_peak:
                    # Pre-cool the building before occupancy starts, during cheaper tariff window
                    sp_p = 22.2
                else:
                    # Setback during unoccupied hours
                    sp_p = 27.0
                    
            hvac_on_p = False
            if step > 0 and predictive_draw[-1] > 0:
                hvac_on_p = True
                
            # Tighter control band for predictive to maintain precise comfort
            if t_in_predictive > (sp_p + 0.3):
                hvac_on_p = True
            elif t_in_predictive < (sp_p - 0.3):
                hvac_on_p = False
                
            q_hvac_p = self.Q_hvac_max if hvac_on_p else 0.0
            elec_p = q_hvac_p / self.COP
            q_int_p = self.Q_internal_base + (occ * self.Q_occupancy)
            
            # RC Model Temperature Update
            dT_p = ((t_out - t_in_predictive)/self.R - q_hvac_p + q_int_p) * dt / self.C
            t_in_predictive += dT_p
            
            cum_energy_p += elec_p * dt
            cum_cost_p += elec_p * dt * tariff
            predictive_t_in.append(t_in_predictive)
            predictive_draw.append(elec_p)
            predictive_setpoint.append(sp_p)
            
        # Calculate overall savings
        energy_savings = (1.0 - (cum_energy_p / cum_energy_r)) * 100.0 if cum_energy_r > 0 else 0
        cost_savings = (1.0 - (cum_cost_p / cum_cost_r)) * 100.0 if cum_cost_r > 0 else 0
        
        # Comfort metrics during occupied hours [Comfort Band: 22.0 to 24.5]
        occupied_steps = sum(occupancies)
        comfort_r = sum(1 for i, t in enumerate(reactive_t_in) if occupancies[i] and (22.0 <= t <= 24.5)) / occupied_steps * 100.0
        comfort_p = sum(1 for i, t in enumerate(predictive_t_in) if occupancies[i] and (22.0 <= t <= 24.5)) / occupied_steps * 100.0
        
        return {
            "times": times,
            "outdoor_temps": outdoor_temps,
            "tariffs": tariffs,
            "occupancy": occupancies,
            "reactive": {
                "temp_in": reactive_t_in,
                "setpoint": reactive_setpoint,
                "hvac_draw": reactive_draw,
                "total_energy": cum_energy_r,
                "total_cost": cum_cost_r,
                "comfort_pct": comfort_r
            },
            "predictive": {
                "temp_in": predictive_t_in,
                "setpoint": predictive_setpoint,
                "hvac_draw": predictive_draw,
                "total_energy": cum_energy_p,
                "total_cost": cum_cost_p,
                "comfort_pct": comfort_p
            },
            "savings": {
                "energy_pct": energy_savings,
                "cost_pct": cost_savings,
                "energy_kwh": cum_energy_r - cum_energy_p,
                "cost_inr": cum_cost_r - cum_cost_p
            }
        }

if __name__ == "__main__":
    sim = ThermostatSimulator()
    res = sim.run_simulation()
    print("Simulation Run Complete!")
    print(f"Reactive - Energy: {res['reactive']['total_energy']:.2f} kWh, Cost: {res['reactive']['total_cost']:.2f} INR, Comfort: {res['reactive']['comfort_pct']:.1f}%")
    print(f"Predictive - Energy: {res['predictive']['total_energy']:.2f} kWh, Cost: {res['predictive']['total_cost']:.2f} INR, Comfort: {res['predictive']['comfort_pct']:.1f}%")
    print(f"Savings - Energy: {res['savings']['energy_pct']:.1f}%, Cost: {res['savings']['cost_pct']:.1f}%")
