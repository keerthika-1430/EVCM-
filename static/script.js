// elements
const bmsVehicle = document.getElementById("bms-vehicle");
const bmsSoc = document.getElementById("bms-soc");
const socBar = document.getElementById("soc-bar");
const bmsVoltage = document.getElementById("bms-voltage");
const bmsCurrent = document.getElementById("bms-current");
const bmsPriority = document.getElementById("bms-priority");

const aiSpeed = document.getElementById("ai-speed");
const aiSlot = document.getElementById("ai-slot");
const aiTime = document.getElementById("ai-time");
const aiCost = document.getElementById("ai-cost");

const slotsList = document.getElementById("slots-list");
const queueTable = document.getElementById("queue-table");

const btnAllocateFast = document.getElementById("btn-allocate-fast");
const btnAllocateSlow = document.getElementById("btn-allocate-slow");
const btnReset = document.getElementById("btn-reset");

// SOC Chart
const ctx = document.getElementById("socChart").getContext("2d");
let socChart = new Chart(ctx, {
    type: "doughnut",
    data: {
        labels: ["SOC", "Remaining"],
        datasets: [{
            data: [0, 100],
            backgroundColor: ["#0d6efd", "#e9ecef"]
        }]
    },
    options: { cutout: "70%" }
});

async function fetchBMS(){
    const res = await fetch("/api/bms");
    return res.json();
}

async function fetchAI(){
    const res = await fetch("/api/recommend");
    return res.json();
}

async function fetchSlots(){
    const res = await fetch("/api/slots");
    return res.json();
}

async function fetchQueue(){
    const res = await fetch("/api/queue");
    return res.json();
}

// render functions
function renderSlots(slots){
    slotsList.innerHTML = "";
    slots.forEach(s => {
        const div = document.createElement("div");
        div.className = "slot d-flex justify-content-between align-items-center";
        div.innerHTML = `
            <div>
              <strong>Slot ${s.id}</strong><br>
              <small>${s.occupied ? "Occupied" : "Free"}</small>
            </div>
            <div class="text-end">
              <div>${s.vehicle_id || "-"}</div>
              <div>${s.time} min</div>
              <div>₹${s.cost}</div>
            </div>
        `;
        div.classList.add(s.occupied ? "slot-occupied" : "slot-free");
        slotsList.appendChild(div);
    });
}

function renderQueue(q){
    if (!q || q.length===0) {
        queueTable.innerHTML = "<p class='text-muted'>No recent vehicles</p>";
        return;
    }
    let html = `<table class="table table-striped"><thead><tr>
        <th>Vehicle</th><th>SOC</th><th>SOH</th><th>Voltage</th><th>Current</th><th>Priority</th>
    </tr></thead><tbody>`;
    q.forEach(v => {
        html += `<tr>
            <td>${v.vehicle_id}</td>
            <td>${v.SOC}</td>
            <td>${v.SOH}</td>
            <td>${v.voltage}</td>
            <td>${v.current}</td>
            <td>${v.priority}</td>
        </tr>`;
    });
    html += "</tbody></table>";
    queueTable.innerHTML = html;
}

async function refreshAll(){
    try {
        const [bms, ai, slots, queue] = await Promise.all([fetchBMS(), fetchAI(), fetchSlots(), fetchQueue()]);
        // BMS
        bmsVehicle.innerText = `Vehicle: ${bms.vehicle_id || "-"}`;
        bmsSoc.innerText = `SOC: ${bms.SOC || 0}%`;
        socBar.style.width = `${bms.SOC || 0}%`;
        bmsVoltage.innerText = `Voltage: ${bms.voltage || 0} V`;
        bmsCurrent.innerText = `Current: ${bms.current || 0} A`;
        bmsPriority.innerText = `Priority: ${bms.priority || "-"}`;

        // SOC chart
        const socVal = bms.SOC || 0;
        socChart.data.datasets[0].data = [socVal, 100 - socVal];
        socChart.update();

        // AI
        aiSpeed.innerText = `Speed: ${ai.charging_speed}`;
        aiSlot.innerText = `Next Slot: ${ai.next_free_slot}`;
        aiTime.innerText = `Est. Time: ${ai.estimated_time_min} min`;
        aiCost.innerText = `Est. Cost: ₹${ai.estimated_cost}`;

        // slots and queue
        renderSlots(slots);
        renderQueue(queue);
    } catch (e) {
        console.error("refresh error", e);
    }
}

// allocate handlers use current bms vehicle or passed id
async function allocate(type){
    const bms = await fetchBMS();
    const body = { vehicle_id: bms.vehicle_id || `V${Date.now()}`, charging_type: type, SOC: bms.SOC || 0 };
    const res = await fetch("/api/allocate", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body) });
    const data = await res.json();
    if (res.ok) {
        alert(`Allocated slot ${data.slot.id}`);
    } else {
        alert(data.message || "Allocation failed");
    }
    refreshAll();
}

btnAllocateFast.addEventListener("click", ()=> allocate("fast"));
btnAllocateSlow.addEventListener("click", ()=> allocate("slow"));
btnReset.addEventListener("click", async ()=>{
    await fetch("/api/reset", { method: "POST" });
    refreshAll();
});

// initial and periodic refresh
refreshAll();
setInterval(refreshAll, 2000);
