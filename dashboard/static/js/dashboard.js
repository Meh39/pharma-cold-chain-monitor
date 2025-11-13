// Dashboard auto-refresh functionality for Pharma Cold Chain Monitoring System

let refreshInterval;
let isConnected = true;
let previousAnomalyCount = 0;
let map;
let vehicleMarkers = {};

// Function to initialize the map
function initializeMap() {
    if (document.getElementById('map')) {
        map = L.map('map').setView([40.7128, -74.0060], 5); // Default to NYC, zoom level 5

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        }).addTo(map);
    }
}

// Function to fetch latest data from the API
async function fetchLatestData() {
    try {
        const response = await fetch('/api/latest_data');
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        updateDashboard(data);
        
        // Update connection status to connected
        if (!isConnected) {
            updateConnectionStatus(true);
        }
        
    } catch (error) {
        console.error('Error fetching data:', error);
        updateConnectionStatus(false);
    }
}

// Function to update the dashboard with new data
function updateDashboard(data) {
    // Handle both single vehicle (object) and multi-vehicle (array) data
    let vehicles = Array.isArray(data) ? data : [data];
    
    // Update vehicles overview table
    updateVehiclesTable(vehicles);

    // Update vehicle cards
    updateVehicleCards(vehicles);

    // Update summary statistics
    updateSummaryStats(vehicles);

    // Update 'Last Update' section
    updateLastUpdate(vehicles);

    fetchActiveAlerts();
    fetchStockoutAlerts();
    
    // Update map
    updateVehicleMap(vehicles);
}

// Function to update the Vehicles Overview table
function updateVehiclesTable(vehicles) {
    const tbody = document.getElementById('vehicles-tbody');
    if (!tbody) return;

    if (!vehicles || vehicles.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="text-center text-muted">
                    <i class="fas fa-info-circle me-2"></i>No vehicles yet
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = '';

    vehicles.forEach(v => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${v.vehicle_id || 'N/A'}</td>
            <td>${typeof v.temperature === 'number' ? v.temperature.toFixed(2) : '--'}</td>
            <td>${typeof v.humidity === 'number' ? v.humidity.toFixed(1) : '--'}</td>
            <td>${typeof v.lat === 'number' ? v.lat.toFixed(5) : '--'}</td>
            <td>${typeof v.lon === 'number' ? v.lon.toFixed(5) : '--'}</td>
            <td>${v.timestamp || 'N/A'}</td>
            <td>
                <button class="btn btn-sm btn-outline-primary" onclick="zoomToVehicle('${v.vehicle_id}')">
                    <i class="fas fa-search-location me-1"></i>Zoom
                </button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// Update the Last Update timestamp at the top of the dashboard
function updateLastUpdate(vehicles) {
    const tsEl = document.getElementById('timestamp');
    if (!tsEl) return;

    if (!vehicles || vehicles.length === 0) {
        tsEl.textContent = '--';
        return;
    }

    // Find the latest timestamp among vehicles
    let latest = null;
    vehicles.forEach(v => {
        if (v.timestamp) {
            const d = new Date(v.timestamp.replace(' ', 'T'));
            if (!latest || d > latest) latest = d;
        }
    });
    tsEl.textContent = latest ? latest.toISOString().slice(0, 19).replace('T', ' ') : (vehicles[0].timestamp || '--');
}

// Function to update vehicle cards
function updateVehicleCards(vehicles) {
    const vehicleCardsContainer = document.getElementById('vehicle-cards-container');
    
    if (!vehicleCardsContainer) return;
    
    // Clear existing cards
    vehicleCardsContainer.innerHTML = '';
    
    // Create a card for each vehicle
    vehicles.forEach(vehicle => {
        const card = createVehicleCard(vehicle);
        vehicleCardsContainer.appendChild(card);
    });
}

// Function to create a vehicle card
function createVehicleCard(vehicle) {
    const card = document.createElement('div');
    card.className = 'col-md-4 mb-4';
    
    const statusClass = vehicle.status === 'OK' ? 'border-success' : 'border-danger';
    const statusBadge = vehicle.status === 'OK' ? 'badge-success' : 'badge-danger';
    const tempColor = vehicle.temperature < 2 || vehicle.temperature > 8 ? 'text-danger' : 'text-primary';
    
    card.innerHTML = `
        <div class="card ${statusClass} border-2">
            <div class="card-header bg-light">
                <h5 class="card-title mb-0">
                    <i class="fas fa-truck me-2"></i>${vehicle.vehicle_id}
                    <span class="badge ${statusBadge} float-end">${vehicle.status}</span>
                </h5>
            </div>
            <div class="card-body">
                <div class="row">
                    <div class="col-6">
                        <h6 class="text-muted mb-2">Temperature</h6>
                        <div class="progress mb-2" style="height: 8px;">
                            <div class="progress-bar ${tempColor === 'text-danger' ? 'bg-danger' : 'bg-primary'}" 
                                 style="width: ${Math.min(Math.max((vehicle.temperature / 10) * 100, 0), 100)}%"></div>
                        </div>
                        <p class="mb-0 ${tempColor}"><strong>${vehicle.temperature}°C</strong></p>
                    </div>
                    <div class="col-6">
                        <h6 class="text-muted mb-2">Humidity</h6>
                        <div class="progress mb-2" style="height: 8px;">
                            <div class="progress-bar bg-info" style="width: ${vehicle.humidity}%"></div>
                        </div>
                        <p class="mb-0 text-info"><strong>${vehicle.humidity}%</strong></p>
                    </div>
                </div>
                <hr>
                <div class="row">
                    <div class="col-12 d-flex justify-content-between align-items-center">
                        <div>
                            <h6 class="text-muted mb-2">Location</h6>
                            <p class="mb-1"><i class="fas fa-map-marker-alt me-2"></i>Lat: ${vehicle.lat}</p>
                            <p class="mb-0"><i class="fas fa-map-marker-alt me-2"></i>Lon: ${vehicle.lon}</p>
                        </div>
                        <button class="btn btn-sm btn-outline-primary" onclick="zoomToVehicle('${vehicle.vehicle_id}')">
                            <i class="fas fa-search-location me-1"></i>Zoom
                        </button>
                    </div>
                </div>
                <hr>
                <small class="text-muted">
                    <i class="fas fa-clock me-1"></i>${vehicle.timestamp}
                </small>
            </div>
        </div>
    `;
    
    return card;
}

// Function to update summary statistics
function updateSummaryStats(vehicles) {
    const totalVehicles = vehicles.length;
    const alertVehicles = vehicles.filter(v => v.status === 'ALERT').length;
    const okVehicles = totalVehicles - alertVehicles;
    
    // Update summary cards if they exist
    const totalElement = document.getElementById('total-vehicles');
    const okElement = document.getElementById('ok-vehicles');
    const alertElement = document.getElementById('alert-vehicles');
    
    if (totalElement) totalElement.textContent = totalVehicles;
    if (okElement) okElement.textContent = okVehicles;
    if (alertElement) alertElement.textContent = alertVehicles;
}

// Function to update vehicle map
function updateVehicleMap(vehicles) {
    if (!map) return;

    vehicles.forEach(vehicle => {
        const { vehicle_id, lat, lon, status, temperature } = vehicle;
        const marker = vehicleMarkers[vehicle_id];

        const icon = L.divIcon({
            className: `custom-div-icon status-${status.toLowerCase()}`,
            html: `<div class="marker-pin"></div><i class="fas fa-truck"></i>`,
            iconSize: [30, 42],
            iconAnchor: [15, 42]
        });

        if (marker) {
            marker.setLatLng([lat, lon]);
            marker.setIcon(icon);
        } else {
            const newMarker = L.marker([lat, lon], { icon }).addTo(map);
            newMarker.on('click', () => {
                map.setView([lat, lon], 13);
                newMarker.openPopup();
            });
            vehicleMarkers[vehicle_id] = newMarker;
        }

        vehicleMarkers[vehicle_id].bindPopup(`<b>${vehicle_id}</b><br>Temp: ${temperature}°C<br>Status: ${status}`);
    });
}



// Function to update anomaly count
function updateAnomalyCount(count) {
    const countElement = document.getElementById('alert-count');
    const alertIndicator = document.getElementById('alert-indicator');
    
    if (countElement) {
        countElement.textContent = count;
    }
    
    // Show alert indicator if new anomalies detected
    if (count > previousAnomalyCount && alertIndicator) {
        alertIndicator.classList.remove('d-none');
        setTimeout(() => {
            alertIndicator.classList.add('d-none');
        }, 5000); // Hide after 5 seconds
    }
    
    previousAnomalyCount = count;
}

// Function to update anomalies table
function updateAnomaliesTable(anomalies) {
    const tbody = document.getElementById('alerts-tbody');
    
    if (!tbody) return;
    
    if (!anomalies || anomalies.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="text-center text-muted">
                    <i class="fas fa-info-circle me-2"></i>No active alerts
                </td>
            </tr>
        `;
        return;
    }
    
    tbody.innerHTML = '';
    
    anomalies.forEach(anomaly => {
        const row = document.createElement('tr');
        
        row.innerHTML = `
            <td>${anomaly.vehicle_id || 'N/A'}</td>
            <td>${anomaly.temperature ? anomaly.temperature.toFixed(1) : '--'}°C</td>
            <td>${anomaly.humidity ? anomaly.humidity.toFixed(1) : '--'}%</td>
            <td><span class="badge bg-danger">${anomaly.status}</span></td>
            <td>${anomaly.timestamp || 'N/A'}</td>
            <td>
                <button class="btn btn-sm btn-outline-danger" onclick="sendAlert('${anomaly.vehicle_id}','${anomaly.timestamp}')">
                    <i class="fas fa-paper-plane me-1"></i>Send Alert
                </button>
            </td>
        `;
        
        tbody.appendChild(row);
    });
}

async function fetchStockoutAlerts() {
    try {
        const response = await fetch('/api/stockout_alerts');
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const alerts = await response.json();
        updateStockoutAlertsTable(alerts);
    } catch (err) {}
}

function updateStockoutAlertsTable(alerts) {
    const tbody = document.getElementById('stockout-alerts-tbody');
    if (!tbody) return;
    if (!alerts || alerts.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center text-muted">
                    <i class="fas fa-info-circle me-2"></i>No stockout alerts
                </td>
            </tr>
        `;
        return;
    }
    tbody.innerHTML = '';
    alerts.forEach(a => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${a.item_id || 'N/A'}</td>
            <td>${a.warehouse_id || 'N/A'}</td>
            <td>${typeof a.qty === 'number' ? a.qty : '--'}</td>
            <td>${typeof a.on_order === 'number' ? a.on_order : '--'}</td>
            <td>${a.timestamp || 'N/A'}</td>
        `;
        tbody.appendChild(row);
    });
}

async function sendAlert(vehicleId, timestamp) {
    try {
        const response = await fetch('/api/alerts/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ vehicle_id: vehicleId, timestamp })
        });
        const res = await response.json();
        if (!response.ok || !res.ok) {
            console.error('Failed to send alert:', res.error || response.statusText);
            return;
        }
        fetchActiveAlerts();
    } catch (err) {
        console.error('Error sending alert:', err);
    }
}

// Function to update connection status indicator
function updateConnectionStatus(connected) {
    isConnected = connected;
    const statusElement = document.getElementById('connection-status');
    
    if (statusElement) {
        if (connected) {
            statusElement.innerHTML = '<i class="fas fa-circle text-success me-1"></i>Connected';
        } else {
            statusElement.innerHTML = '<i class="fas fa-circle text-danger me-1"></i>Disconnected';
        }
    }
}

// Zoom to vehicle marker by id
function zoomToVehicle(vehicleId) {
    if (!map) return;
    const marker = vehicleMarkers[vehicleId];
    if (marker) {
        const latLng = marker.getLatLng();
        map.setView(latLng, 13);
        marker.openPopup();
    }
}

// Fetch anomalies from backend endpoint and update table and count
async function fetchActiveAlerts() {
    try {
        const response = await fetch('/api/recent_alerts');
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const alerts = await response.json();
        updateAnomalyCount(alerts.length);
        updateAnomaliesTable(alerts);
    } catch (err) {
        console.error('Error fetching active alerts:', err);
    }
}

// Function to start auto-refresh
function startAutoRefresh() {
    // Fetch data immediately on page load
    fetchLatestData();
    fetchActiveAlerts();
    
    // Set up interval to refresh every 10 seconds
    refreshInterval = setInterval(() => { fetchLatestData(); fetchActiveAlerts(); fetchStockoutAlerts(); }, 10000);
}

// Function to stop auto-refresh
function stopAutoRefresh() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
}

// Initialize dashboard when page loads
document.addEventListener('DOMContentLoaded', function() {
    initializeMap();
    startAutoRefresh();
    
    // Add manual refresh button functionality (optional)
    const refreshIcon = document.querySelector('.fa-sync-alt');
    if (refreshIcon) {
        refreshIcon.parentElement.style.cursor = 'pointer';
        refreshIcon.parentElement.addEventListener('click', function() {
            fetchLatestData();
            
            // Add spinning animation
            refreshIcon.classList.add('fa-spin');
            setTimeout(() => {
                refreshIcon.classList.remove('fa-spin');
            }, 1000);
        });
    }
});

// Clean up when page is unloaded
window.addEventListener('beforeunload', function() {
    stopAutoRefresh();
});