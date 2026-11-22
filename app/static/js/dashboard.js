document.addEventListener('DOMContentLoaded', () => {
    fetch('/api/dashboard/charts')
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response error fetching chart telemetry');
            }
            return response.json();
        })
        .then(data => {
            initGenerationTrendChart(data.generation_trend);
            initSludgeTypeChart(data.sludge_types);
        })
        .catch(err => {
            console.error('Failed to load dashboard charts:', err);
        });
});

function initGenerationTrendChart(trendData) {
    const ctx = document.getElementById('generationTrendChart');
    if (!ctx || !trendData) return;

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: trendData.labels,
            datasets: [
                {
                    label: 'Wastewater Treated (m³)',
                    data: trendData.wastewater_m3,
                    backgroundColor: 'rgba(59, 130, 246, 0.7)',
                    borderColor: '#3b82f6',
                    borderWidth: 1,
                    yAxisID: 'y_ww',
                    borderRadius: 3
                },
                {
                    label: 'Wet Sludge (kg)',
                    data: trendData.sludge_kg,
                    type: 'line',
                    borderColor: '#f59e0b',
                    backgroundColor: '#f59e0b',
                    tension: 0.25,
                    borderWidth: 2,
                    pointRadius: 4,
                    yAxisID: 'y_sludge'
                },
                {
                    label: 'Moisture (%)',
                    data: trendData.moisture_pct,
                    type: 'line',
                    borderColor: '#10b981',
                    backgroundColor: '#10b981',
                    borderDash: [4, 4],
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 3,
                    yAxisID: 'y_moisture'
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: 'index',
                intersect: false,
            },
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        boxWidth: 12,
                        padding: 10,
                        font: { size: 11 }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            let label = context.dataset.label || '';
                            if (label.includes('Wastewater')) return ` ${label}: ${context.raw} m³`;
                            if (label.includes('Sludge')) return ` ${label}: ${context.raw} kg`;
                            if (label.includes('Moisture')) return ` ${label}: ${context.raw}%`;
                            return ` ${label}: ${context.raw}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { font: { size: 10 } }
                },
                y_ww: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    title: { display: true, text: 'Wastewater (m³)', font: { size: 10 } },
                    grid: { color: '#f1f5f9' },
                    ticks: { font: { size: 9 } }
                },
                y_sludge: {
                    type: 'linear',
                    display: true,
                    position: 'right',
                    title: { display: true, text: 'Sludge (kg)', font: { size: 10 } },
                    grid: { drawOnChartArea: false },
                    ticks: { font: { size: 9 } }
                },
                y_moisture: {
                    type: 'linear',
                    display: false,
                    position: 'right',
                    min: 80,
                    max: 100,
                    grid: { drawOnChartArea: false }
                }
            }
        }
    });
}

function initSludgeTypeChart(chartData) {
    const ctx = document.getElementById('sludgeTypeChart');
    if (!ctx || !chartData) return;

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: chartData.labels,
            datasets: [{
                data: chartData.data,
                backgroundColor: [
                    '#3b82f6', // primary blue
                    '#10b981', // green
                    '#f59e0b', // amber
                    '#8b5cf6'  // purple
                ],
                borderWidth: 2,
                borderColor: '#ffffff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        boxWidth: 10,
                        padding: 10,
                        font: { size: 10 }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return ` ${context.label}: ${context.raw} m³`;
                        }
                    }
                }
            },
            cutout: '65%'
        }
    });
}
