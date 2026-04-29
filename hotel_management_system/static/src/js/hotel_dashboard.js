/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import {
    Component,
    onMounted,
    onWillStart,
    onWillUnmount,
    useRef,
    useState,
} from "@odoo/owl";

class HotelDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.state = useState({
            loading: true,
            data: {
                kpis: {
                    daily_bookings: 0,
                    weekly_bookings: 0,
                    occupancy_rate: 0,
                    revenue: 0,
                    available_rooms: 0,
                    total_rooms: 0,
                },
                charts: {
                    booking_trend: { labels: [], values: [] },
                    revenue_analytics: { labels: [], values: [] },
                    room_status_distribution: { labels: [], values: [] },
                },
            },
        });

        this.bookingTrendRef = useRef("bookingTrendChart");
        this.revenueRef = useRef("revenueChart");
        this.roomStatusRef = useRef("roomStatusChart");
        this.chartInstances = [];

        onWillStart(async () => {
            await this.loadData();
        });

        onMounted(() => {
            if (!this.state.loading) {
                this.renderCharts();
            }
        });

        onWillUnmount(() => {
            this.destroyCharts();
        });
    }

    formatCurrency(amount) {
        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 0,
        }).format(amount || 0);
    }

    async loadData() {
        this.state.loading = true;
        try {
            const data = await this.orm.call("hotel.booking", "get_dashboard_data", []);
            this.state.data = data;
        } catch (e) {
            console.error("Dashboard load error:", e);
        }
        this.state.loading = false;
        // render charts after state updates
        setTimeout(() => this.renderCharts(), 50);
    }

    destroyCharts() {
        for (const chart of this.chartInstances) {
            try { chart.destroy(); } catch (_) {}
        }
        this.chartInstances = [];
    }

    renderCharts() {
        this.destroyCharts();
        const Chart = window.Chart;
        if (!Chart) {
            console.warn("Chart.js not loaded");
            return;
        }

        const accent = "#1a4a3a";
        const accentLight = "rgba(26,74,58,0.12)";
        const amber = "#b86e00";
        const amberLight = "rgba(184,110,0,0.12)";

        // Booking Trend
        const bookingTrend = this.state.data.charts.booking_trend;
        if (this.bookingTrendRef.el) {
            const trendChart = new Chart(this.bookingTrendRef.el, {
                type: "line",
                data: {
                    labels: bookingTrend.labels,
                    datasets: [{
                        label: "Bookings",
                        data: bookingTrend.values,
                        borderColor: accent,
                        backgroundColor: accentLight,
                        fill: true,
                        tension: 0.4,
                        pointRadius: 4,
                        pointBackgroundColor: accent,
                        borderWidth: 2,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: { stepSize: 1 },
                            grid: { color: "rgba(0,0,0,0.05)" },
                        },
                        x: { grid: { display: false } },
                    },
                },
            });
            this.chartInstances.push(trendChart);
        }

        // Revenue Bar Chart
        const revenue = this.state.data.charts.revenue_analytics;
        if (this.revenueRef.el) {
            const revenueChart = new Chart(this.revenueRef.el, {
                type: "bar",
                data: {
                    labels: revenue.labels,
                    datasets: [{
                        label: "Revenue",
                        data: revenue.values,
                        backgroundColor: amber,
                        borderRadius: 5,
                        borderSkipped: false,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        y: {
                            beginAtZero: true,
                            grid: { color: "rgba(0,0,0,0.05)" },
                        },
                        x: { grid: { display: false } },
                    },
                },
            });
            this.chartInstances.push(revenueChart);
        }

        // Room Status Doughnut
        const roomStatus = this.state.data.charts.room_status_distribution;
        if (this.roomStatusRef.el) {
            const roomStatusChart = new Chart(this.roomStatusRef.el, {
                type: "doughnut",
                data: {
                    labels: roomStatus.labels,
                    datasets: [{
                        data: roomStatus.values,
                        backgroundColor: ["#2d7a5f", "#c0392b", "#b86e00", "#185fa5"],
                        borderWidth: 2,
                        borderColor: "#fff",
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "60%",
                    plugins: {
                        legend: {
                            position: "bottom",
                            labels: { padding: 16, font: { size: 12 } },
                        },
                    },
                },
            });
            this.chartInstances.push(roomStatusChart);
        }
    }
}

HotelDashboard.template = "hotel_management_system.HotelDashboard";
registry.category("actions").add("hotel_management_system.dashboard", HotelDashboard);
