import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import Plotly from 'plotly.js-dist-min';
import './App.css'

const LoginPage = () => {
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    email: '',
    emp_id: ''
  });
  const [flashMessages, setFlashMessages] = useState([]);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    try {
      const response = await fetch('/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: new URLSearchParams(formData)
      });
      
      if (response.ok) {
        window.location.href = '/dashboard';
      } else {
        const data = await response.json();
        setFlashMessages([{ category: 'error', message: data.message || 'Login failed' }]);
      }
    } catch (error) {
      setFlashMessages([{ category: 'error', message: 'Network error. Please try again.' }]);
    }
  };

  return (
    <div className="login-container">
      <div className="login-box">
        <div className="login-header">
          <div className="logo-icon">
            <svg viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/>
            </svg>
          </div>
          <h1>Employee Login</h1>
          <p>Please enter your credentials</p>
        </div>

        {flashMessages.map((msg, index) => (
          <div key={index} className={`alert alert-${msg.category}`}>
            {msg.message}
          </div>
        ))}

        <div className="login-form">
          <div className="form-group">
            <label htmlFor="email">EMAIL ADDRESS</label>
            <input 
              type="email" 
              id="email" 
              name="email" 
              placeholder="Enter your email" 
              value={formData.email}
              onChange={handleInputChange}
              required 
            />
          </div>

          <div className="form-group">
            <label htmlFor="emp_id">EMPLOYEE ID</label>
            <input 
              type="text" 
              id="emp_id" 
              name="emp_id" 
              placeholder="Enter your employee ID" 
              value={formData.emp_id}
              onChange={handleInputChange}
              required 
            />
          </div>

          <button type="button" className="login-btn" onClick={handleSubmit}>
            LOGIN
          </button>
        </div>

        <div className="forgot-password">
          <a href="#">Forgot password?</a>
        </div>
      </div>
    </div>
  );
};

const Dashboard = () => {
  const [userData, setUserData] = useState({
    user_name: 'User',
    empid: 'N/A',
    role: 'Employee',
    team: 'N/A',
    tenure: 'N/A'
  });
  const [activeSection, setActiveSection] = useState('main');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [currentData, setCurrentData] = useState([]);
  const [currentTable, setCurrentTable] = useState('closure');
  const [selectedColumns, setSelectedColumns] = useState([]);
  const [allColumns, setAllColumns] = useState([]);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [exportModalOpen, setExportModalOpen] = useState(false);
  const [dateFilterModalOpen, setDateFilterModalOpen] = useState(false);
  const [columnModalOpen, setColumnModalOpen] = useState(false);
  const [analyticsData, setAnalyticsData] = useState({
    cards: {
      submissions: { total: 0, monthly: [] },
      client_submissions: { total: 0, monthly: [] },
      interviews: { total: 0, monthly: [] },
      closures: { total: 0, monthly: [] },
      starts: { total: 0, monthly: [] }
    }
  });

  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const start = urlParams.get('start_date') || new Date().toISOString().split('T')[0];
    const end = urlParams.get('end_date') || new Date().toISOString().split('T')[0];
    setStartDate(start);
    setEndDate(end);
    
    fetchUserData();
    loadInitialData();
  }, []);

  const fetchUserData = async () => {
    try {
      const response = await fetch('/api/user-info');
      if (response.ok) {
        const data = await response.json();
        setUserData(data);
      }
    } catch (error) {
      console.error('Error fetching user data:', error);
    }
  };

  const loadInitialData = () => {
    fetchAnalyticsData();
    loadLineChart();
    loadZeroAlerts();
    loadCallsPieChart();
    loadGaugeChart();
    loadPeriodOptions('yearly');
    loadWeeklyAreaChart();
    loadClientHeatmap();
  };

  const fetchAnalyticsData = async () => {
    try {
      const response = await fetch(`/api/data?start_date=${startDate}&end_date=${endDate}`);
      if (response.ok) {
        const data = await response.json();
        setAnalyticsData(data.analytics);
        createChartsDirectly(data.analytics.cards);
      }
    } catch (error) {
      console.error('Error fetching analytics:', error);
    }
  };

  const showSection = (section) => {
    setActiveSection(section);
    updatePageTitle(section);
    
    if (section === 'data') {
      loadTableData();
    } else if (section === 'analytics') {
      loadEnhancedAnalytics();
    }
  };

  const updatePageTitle = (section) => {
    const titles = {
      'main': {
        title: 'Dashboard Overview',
        subtitle: 'Monitor your key metrics and performance'
      },
      'analytics': {
        title: 'Advanced Analytics',
        subtitle: 'Deep dive into closures and starts analysis'
      },
      'data': {
        title: 'Data Management',
        subtitle: 'Export and manage your data records'
      }
    };

    const pageData = titles[section] || titles['main'];
    document.getElementById('pageTitle').textContent = pageData.title;
    document.getElementById('pageSubtitle').textContent = pageData.subtitle;
  };

  const toggleSidebar = () => {
    const sidebar = document.querySelector('.sidebar');
    const mainWrapper = document.querySelector('.main-wrapper');
    
    sidebar.classList.toggle('show');
    if (window.innerWidth <= 1024) {
      sidebar.classList.toggle('collapsed');
    }
  };

  const refreshDashboard = () => {
    const btn = document.querySelector('.refresh-btn');
    const icon = btn?.querySelector('i');
    
    if (icon) {
      icon.classList.add('fa-spin');
      btn.disabled = true;
    }

    setTimeout(() => {
      if (activeSection === 'main') {
        loadInitialData();
      } else if (activeSection === 'analytics') {
        loadEnhancedAnalytics();
      } else if (activeSection === 'data') {
        loadTableData();
      }

      if (icon) {
        icon.classList.remove('fa-spin');
        btn.disabled = false;
      }
      
      showRefreshSuccess();
    }, 1000);
  };

  const showRefreshSuccess = () => {
    const alertContainer = document.getElementById('alert-container');
    const successAlert = document.createElement('div');
    successAlert.className = 'refresh-success';
    successAlert.innerHTML = '<i className="fas fa-check-circle"></i> Data refreshed successfully';
    successAlert.style.cssText = `
      position: fixed;
      top: 80px;
      right: 20px;
      background: #48bb78;
      color: white;
      padding: 12px 20px;
      border-radius: 8px;
      box-shadow: 0 4px 6px rgba(0,0,0,0.1);
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 14px;
      z-index: 1000;
      animation: slideIn 0.3s ease-out;
    `;

    document.body.appendChild(successAlert);
    setTimeout(() => {
      successAlert.style.animation = 'slideOut 0.3s ease-out';
      setTimeout(() => successAlert.remove(), 300);
    }, 3000);
  };

  const loadAllTimeData = async () => {
    try {
      const response = await fetch('/api/employee-date-range');
      const data = await response.json();
      if (data.has_data) {
        const baseUrl = window.location.pathname;
        const newUrl = `${baseUrl}?start_date=${data.start_date}&end_date=${data.end_date}`;
        window.location.href = newUrl;
      }
    } catch (error) {
      console.error('Error loading all time data:', error);
    }
  };

  const loadLineChart = async () => {
    try {
      const response = await fetch(`/api/line-chart-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      if (!data.error) {
        Plotly.newPlot('line-trend-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Error loading line chart:', error);
    }
  };

  const loadLineChartPeriodOptions = async (viewType) => {
    const periodSelect = document.getElementById('lineChartPeriod');
    const weekSelect = document.getElementById('lineChartWeek');
    
    periodSelect.style.display = viewType === 'monthly' ? 'inline-block' : 'none';
    weekSelect.style.display = 'none';
    
    if (viewType === 'monthly') {
      try {
        const response = await fetch(`/api/chart-periods?view_type=monthly&start_date=${startDate}&end_date=${endDate}`);
        const data = await response.json();
        
        periodSelect.innerHTML = '<option value="">Select month...</option>';
        data.periods.forEach(period => {
          const option = document.createElement('option');
          option.value = period.value;
          option.textContent = period.label;
          periodSelect.appendChild(option);
        });
        
        if (data.periods.length > 0) {
          periodSelect.value = data.periods[0].value;
          updateLineChartView();
        }
      } catch (error) {
        console.error('Error loading period options:', error);
      }
    }
  };

  const updateLineChartView = async () => {
    const selectedPeriod = document.getElementById('lineChartPeriod')?.value;
    const selectedWeek = document.getElementById('lineChartWeek')?.value;
    const weekSelect = document.getElementById('lineChartWeek');
    
    if (!selectedPeriod) return;
    
    weekSelect.style.display = 'inline-block';
    
    let url;
    if (selectedWeek === 'all' || !selectedWeek) {
      weekSelect.value = 'all';
      url = `/api/line-chart-data?view_type=monthly&period=${selectedPeriod}`;
    } else {
      const weekPeriod = `${selectedPeriod}-W${selectedWeek}`;
      url = `/api/line-chart-data?view_type=weekly&period=${weekPeriod}`;
    }
    
    try {
      const response = await fetch(url);
      const data = await response.json();
      if (!data.error) {
        Plotly.newPlot('line-trend-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Error updating line chart:', error);
    }
  };

  const loadPeriodOptions = async (viewType) => {
    const periodSelect = document.getElementById('chartPeriod');
    if (!periodSelect) return;
    
    try {
      const response = await fetch(`/api/chart-periods?view_type=${viewType}&start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      periodSelect.innerHTML = '<option value="">Select period...</option>';
      data.periods.forEach(period => {
        const option = document.createElement('option');
        option.value = period.value;
        option.textContent = period.label;
        periodSelect.appendChild(option);
      });

      if (data.periods.length > 0) {
        periodSelect.value = data.periods[0].value;
        updateChartView();
      }
    } catch (error) {
      console.error('Error loading periods:', error);
    }
  };

  const updateChartView = async () => {
    const viewType = document.getElementById('chartViewType')?.value || 'yearly';
    const selectedPeriod = document.getElementById('chartPeriod')?.value;
    
    if (!selectedPeriod) return;

    try {
      const response = await fetch(`/api/chart-config?view_type=${viewType}&period=${selectedPeriod}&start_date=${startDate}&end_date=${endDate}`);
      const config = await response.json();
      
      if (!config.error) {
        Plotly.newPlot('clustered-bar-chart', config.traces, config.layout, config.config);
      }
    } catch (error) {
      console.error('Error fetching chart config:', error);
    }
  };

  const loadCallsPieChart = async () => {
    try {
      const response = await fetch(`/api/calls-pie-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        data.layout = {
          showlegend: false,
          margin: { t: 5, r: 5, b: 5, l: 5 },
          paper_bgcolor: 'transparent',
          plot_bgcolor: 'transparent',
          font: { size: 9, color: '#374151' },
          width: 140,
          height: 140
        };

        if (data.traces && data.traces[0]) {
          data.traces[0].textposition = 'inside';
          data.traces[0].textinfo = 'percent';
        }

        Plotly.newPlot('calls-pie-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Error loading pie chart:', error);
    }
  };

  const loadGaugeChart = async () => {
    try {
      const response = await fetch(`/api/gauge-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        Plotly.newPlot('gauge-chart', data.traces, data.layout, data.config);
        
        const badge = document.getElementById('achievement-badge');
        if (badge && data.traces[0].value >= data.traces[0].gauge.threshold.value) {
          badge.style.display = 'block';
        } else if (badge) {
          badge.style.display = 'none';
        }
      }
    } catch (error) {
      console.error('Error loading gauge chart:', error);
    }
  };

  const loadWeeklyAreaChart = async () => {
    try {
      const response = await fetch(`/api/weekly-submissions-interviews?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        Plotly.newPlot('weekly-area-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Weekly chart error:', error);
    }
  };

  const loadClientHeatmap = async () => {
    try {
      const response = await fetch(`/api/heatmap-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        generateHeatmap(data.data);
      }
    } catch (error) {
      console.error('Heatmap error:', error);
    }
  };

  const generateHeatmap = (data) => {
    if (!data || data.length === 0) {
      document.getElementById('client-heatmap').innerHTML = '<div style="text-align:center;color:#999;padding:20px;">No data available</div>';
      return;
    }
    
    data.sort((a, b) => new Date(a.date) - new Date(b.date));
    
    const container = document.getElementById('client-heatmap');
    const maxValue = Math.max(...data.map(d => d.value));
    
    const grid = document.createElement('div');
    grid.className = 'heatmap-grid';
    
    data.forEach(day => {
      const cell = document.createElement('div');
      cell.className = 'heatmap-cell';
      cell.style.backgroundColor = getHeatmapColor(day.value, maxValue);
      cell.title = `${day.date}: ${day.value} client submissions`;
      grid.appendChild(cell);
    });
    
    const heatmapContainer = document.createElement('div');
    heatmapContainer.className = 'heatmap-container';
    heatmapContainer.appendChild(grid);
    heatmapContainer.appendChild(createLegend(maxValue));
    
    container.innerHTML = '';
    container.appendChild(heatmapContainer);
  };

  const getHeatmapColor = (value, maxValue) => {
    if (value === 0) return '#f1f5f9';
    if (value === maxValue) return '#fbbf24';
    
    const intensity = value / maxValue;
    const colors = ['#dbeafe', '#93c5fd', '#3b82f6', '#1d4ed8', '#1e40af'];
    const index = Math.min(Math.floor(intensity * colors.length), colors.length - 1);
    return colors[index];
  };

  const createLegend = (maxValue) => {
    const legend = document.createElement('div');
    legend.className = 'heatmap-legend';
    
    legend.innerHTML = `
      <span>Less</span>
      <div class="legend-item" style="background: #f1f5f9"></div>
      <div class="legend-item" style="background: #dbeafe"></div>
      <div class="legend-item" style="background: #93c5fd"></div>
      <div class="legend-item" style="background: #3b82f6"></div>
      <div class="legend-item" style="background: #1d4ed8"></div>
      <span>More</span>
      <span style="margin-left: 8px;">Max: ${maxValue}</span>
    `;
    
    return legend;
  };

  const loadZeroAlerts = async () => {
    try {
      const response = await fetch(`/api/zero-alerts?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      showAlerts(data);
    } catch (error) {
      console.error('Error loading alerts:', error);
    }
  };

  const showAlerts = (data) => {
    const container = document.getElementById('alert-container');
    
    if (data.zero_days === 0) {
      container.style.display = 'none';
      return;
    }
    
    const isAlert = data.consecutive_streak >= 5;
    const bgColor = isAlert ? '#fef2f2' : '#eff6ff';
    const borderColor = isAlert ? '#ef4444' : '#3b82f6';
    
    let alertHTML = `<div class="alert" style="background: ${bgColor}; border-left: 4px solid ${borderColor}; padding: 10px 20px; margin: 0; border-radius: 0; font-size: 13px; font-weight: 500;">
      📊 ${data.zero_days} out of ${data.total_present_days} working days with zero client submissions`;
    
    if (isAlert) {
      alertHTML += `<span style="animation: textBlink 1.5s infinite;">⚠️ Current streak: ${data.consecutive_streak} consecutive days!</span>`;
    }
    
    alertHTML += `</div>`;
    
    container.innerHTML = alertHTML;
    container.style.display = 'block';
  };

  const createChartsDirectly = (analyticsData) => {
    const chartConfigs = [
      { id: 'chart-submissions', data: analyticsData.submissions?.monthly || [], color: '#4299e1' },
      { id: 'chart-client-submissions', data: analyticsData.client_submissions?.monthly || [], color: '#48bb78' },
      { id: 'chart-interviews', data: analyticsData.interviews?.monthly || [], color: '#ed8936' },
      { id: 'chart-closures', data: analyticsData.closures?.monthly || [], color: '#f56565' },
      { id: 'chart-starts', data: analyticsData.starts?.monthly || [], color: '#38b2ac' }
    ];

    chartConfigs.forEach(config => {
      const element = document.getElementById(config.id);
      if (!element) return;
      
      const values = config.data.map(d => d.value);
      const months = config.data.map(d => {
        const [year, month] = d.month.split('-');
        const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
        return `${monthNames[parseInt(month) - 1]} ${year}`;
      });

      if (values.length > 0) {
        Plotly.newPlot(config.id, [{
          x: months,
          y: values,
          type: 'scatter',
          mode: 'lines+markers',
          line: { color: config.color, width: 2 },
          marker: { color: config.color, size: 4 },
          hovertemplate: '<b>%{x}</b><br>Count: %{y}<extra></extra>'
        }], {
          height: 40,
          margin: { t: 2, r: 2, b: 2, l: 2 },
          showlegend: false,
          xaxis: { showticklabels: false, showgrid: false },
          yaxis: { showticklabels: false, showgrid: false },
          paper_bgcolor: 'transparent',
          plot_bgcolor: 'transparent'
        }, {
          displayModeBar: false
        });
      }
    });
  };

  const loadTableData = async () => {
    try {
      const response = await fetch(`/api/table-data?table=${currentTable}&page=${currentPage}&start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      setCurrentData(data);
      displayTable(data);
      updatePagination(data);
      loadColumnSelector(data.columns);
    } catch (error) {
      console.error('Error loading table data:', error);
    }
  };

  const displayTable = (data) => {
    const thead = document.getElementById('tableHead');
    const tbody = document.getElementById('tableBody');

    if (!data.rows || data.rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="10">No data found</td></tr>';
      thead.innerHTML = '';
      return;
    }

    thead.innerHTML = `<tr>${data.columns.map(col => `<th>${col}</th>`).join('')}</tr>`;
    tbody.innerHTML = data.rows.map(row =>
      `<tr>${row.map(cell => `<td title="${cell}">${cell || ''}</td>`).join('')}</tr>`
    ).join('');
  };

  const updatePagination = (data) => {
    setTotalPages(data.total_pages);
    document.getElementById('recordsInfo').textContent = 
      `${data.start_record}-${data.end_record} of ${data.total_records}`;
    document.getElementById('pageInfo').textContent = `Page ${currentPage} of ${totalPages}`;

    document.getElementById('prevBtn').disabled = currentPage === 1;
    document.getElementById('nextBtn').disabled = currentPage === totalPages;
  };

  const changePage = (direction) => {
    setCurrentPage(prev => {
      const newPage = prev + direction;
      if (newPage < 1) return 1;
      if (newPage > totalPages) return totalPages;
      return newPage;
    });
  };

  useEffect(() => {
    if (activeSection === 'data') {
      loadTableData();
    }
  }, [currentPage, currentTable]);

  const loadColumnSelector = (columns) => {
    if (!columns || columns.length === 0) return;

    setAllColumns(columns);
    setSelectedColumns([...columns]);

    const grid = document.getElementById('columnsGrid');
    if (grid) {
      grid.innerHTML = columns.map((col, idx) =>
        `<div class="column-option selected" onclick="toggleColumn('${col}', this)">
          <label class="custom-checkbox">
            <input type="checkbox" checked onchange="event.stopPropagation(); toggleColumn('${col}', this.closest('.column-option'))">
            <span class="checkmark"></span>
          </label>
          <span class="column-label">${col}</span>
        </div>`
      ).join('');
    }

    updateColumnCount();
  };

  const updateColumnCount = () => {
    const selected = document.querySelectorAll('.column-option.selected').length;
    const total = document.querySelectorAll('.column-option').length;
    const selectedCountEl = document.getElementById('selectedCount');
    const totalCountEl = document.getElementById('totalCount');
    
    if (selectedCountEl) selectedCountEl.textContent = selected;
    if (totalCountEl) totalCountEl.textContent = total;
  };

  const loadEnhancedAnalytics = async () => {
    document.getElementById('trend-chart').innerHTML = 
      '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#666;"><i class="fas fa-spinner fa-spin"></i> Loading trend...</div>';
    document.getElementById('margin-chart').innerHTML = 
      '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#666;"><i class="fas fa-spinner fa-spin"></i> Loading margins...</div>';

    loadAnalyticsCards(startDate, endDate);
    loadTrendChart(startDate, endDate);
    loadMarginChart(startDate, endDate);
    loadMarginCard(startDate, endDate);
    loadClientWiseChart(startDate, endDate);
    loadSourceWiseChart(startDate, endDate);
    loadClientManagerChart(startDate, endDate);
    loadGeoWiseTable(startDate, endDate);
    loadMiniRanking();
  };

  const loadAnalyticsCards = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/enhanced-metrics?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      document.getElementById('lastClosureDate').textContent = data.last_closure_date || 'No data';
      document.getElementById('lastStartDate').textContent = data.last_start_date || 'No data';
      document.getElementById('totalClosures').textContent = data.total_closures;
      document.getElementById('totalStarts').textContent = data.total_starts;
    } catch (error) {
      console.error('Cards error:', error);
    }
  };

  const loadTrendChart = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/analytics-trend?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        data.layout.margin = { t: 5, r: 30, b: 200, l: 50 };
        data.layout.showlegend = false;
        data.layout.title = '';
        
        Plotly.newPlot('trend-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Trend error:', error);
    }
  };

  const loadMarginChart = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/margin-trend?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error && data.months.length > 0) {
        const trace = {
          x: data.months,
          y: data.highest,
          type: 'scatter',
          mode: 'lines+markers',
          line: { color: '#4299e1', width: 3 },
          marker: {
            color: data.highest.map((val, i) =>
              val === Math.max(...data.highest) ? '#27ae60' :
              val === Math.min(...data.highest) ? '#e74c3c' : '#4299e1'
            ),
            size: 10
          },
          hovertemplate: '<b>%{x}</b><br>$%{y}<extra></extra>'
        };

        const layout = {
          title: 'Monthly Margin Trend',
          height: 400,
          margin: { t: 60, r: 30, b: 200, l: 60 },
          yaxis: { title: 'Margin ($)', tickprefix: '$' },
          xaxis: { title: 'Month' }
        };

        Plotly.newPlot('margin-chart', [trace], layout, { displayModeBar: false });
      }
    } catch (error) {
      console.error('Margin chart error:', error);
    }
  };

  const loadMarginCard = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/margin-analysis?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      const avgDisplay = document.getElementById('marginAvgDisplay');
      const tooltipHighest = document.getElementById('tooltipHighest');
      const tooltipLowest = document.getElementById('tooltipLowest');
      const tooltipDeals = document.getElementById('tooltipDeals');

      if (!data.error && data.total_deals > 0) {
        if (avgDisplay) avgDisplay.textContent = `$${Math.round(data.average_margin)}`;
        if (tooltipHighest) tooltipHighest.textContent = `$${Math.round(data.highest_margin)}`;
        if (tooltipLowest) tooltipLowest.textContent = `$${Math.round(data.lowest_margin)}`;
        if (tooltipDeals) tooltipDeals.textContent = data.total_deals;

        const trace = {
          x: [1, 2, 3],
          y: [data.lowest_margin, data.average_margin, data.highest_margin],
          type: 'scatter',
          mode: 'lines+markers',
          line: { color: '#4299e1', width: 2, shape: 'spline' },
          marker: { color: ['#e74c3c', '#4299e1', '#27ae60'], size: 4 },
          showlegend: false,
          hoverinfo: 'none'
        };

        const layout = {
          width: 70,
          height: 35,
          margin: { t: 0, r: 0, b: 0, l: 0 },
          xaxis: { visible: false },
          yaxis: { visible: false },
          paper_bgcolor: 'transparent',
          plot_bgcolor: 'transparent'
        };

        Plotly.newPlot('marginMiniChart', [trace], layout, {
          displayModeBar: false,
          staticPlot: true
        });
      }
    } catch (error) {
      console.error('Margin card error:', error);
    }
  };

  const loadClientWiseChart = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/client-wise-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        Plotly.newPlot('client-wise-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Client-wise chart error:', error);
    }
  };

  const loadSourceWiseChart = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/source-wise-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        Plotly.newPlot('source-wise-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Source-wise chart error:', error);
    }
  };

  const loadClientManagerChart = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/client-manager-wise-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        Plotly.newPlot('client-manager-chart', data.traces, data.layout, data.config);
      }
    } catch (error) {
      console.error('Client manager chart error:', error);
    }
  };

  const loadGeoWiseTable = async (startDate, endDate) => {
    try {
      const response = await fetch(`/api/geo-wise-data?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      if (!data.error) {
        let tableHTML = `
          <table class="geo-table">
            <thead>
              <tr>
                <th><i class="fas fa-globe"></i> GEO</th>
                <th class="number-cell">Closures</th>
                <th class="number-cell">Starts</th>
              </tr>
            </thead>
            <tbody>
        `;

        data.geo_data.forEach(row => {
          const rowClass = row.geo === 'Total' ? 'total-row' : '';
          tableHTML += `
            <tr class="${rowClass}">
              <td>${row.geo}</td>
              <td class="number-cell">${row.closures}</td>
              <td class="number-cell">${row.starts}</td>
            </tr>
          `;
        });

        tableHTML += '</tbody></table>';
        document.getElementById('geo-wise-table').innerHTML = tableHTML;
      }
    } catch (error) {
      console.error('GEO table error:', error);
    }
  };

  const loadMiniRanking = async () => {
    try {
      const response = await fetch(`/api/team-ranking?start_date=${startDate}&end_date=${endDate}`);
      const data = await response.json();
      
      const color = data.user_closures > data.team_avg ? '🟢' :
        data.user_closures < data.team_avg * 0.8 ? '🔴' : '🟡';

      const daysSinceText = data.days_since_closure === null ? 'Never' :
        data.days_since_closure === 0 ? 'Today' :
        data.days_since_closure === 1 ? 'Yesterday' :
        `${data.days_since_closure} days ago`;

      document.getElementById('miniRank').textContent = `#${data.rank} of ${data.total_members}`;
      document.getElementById('miniClosures').textContent = `${data.user_closures} ${color} (Avg: ${data.team_avg})`;
      
      if (document.getElementById('daysSince')) {
        document.getElementById('daysSince').textContent = daysSinceText;
      }
    } catch (error) {
      console.error('Team ranking error:', error);
    }
  };

  const openDateFilterModal = () => {
    setDateFilterModalOpen(true);
    populateYearDropdown();
    
    const currentMonth = new Date().getMonth() + 1;
    const modalMonth = document.getElementById('modal_month');
    if (modalMonth) {
      modalMonth.value = currentMonth.toString().padStart(2, '0');
    }
  };

  const populateYearDropdown = async () => {
    try {
      const response = await fetch('/api/employee-date-range');
      const data = await response.json();
      
      const yearSelect = document.getElementById('modal_year');
      if (yearSelect && data.has_data) {
        yearSelect.innerHTML = '';
        
        const startYear = new Date(data.start_date).getFullYear();
        const currentYear = new Date().getFullYear();

        for (let year = currentYear; year >= startYear; year--) {
          const option = document.createElement('option');
          option.value = year;
          option.textContent = year;
          if (year === currentYear) {
            option.selected = true;
          }
          yearSelect.appendChild(option);
        }
      }
    } catch (error) {
      console.error('Error populating year dropdown:', error);
    }
  };

  const applyDateFilterFromModal = () => {
    const selectedMonth = document.getElementById('modal_month')?.value;
    const selectedYear = document.getElementById('modal_year')?.value;

    if (!selectedMonth || !selectedYear) {
      alert('Please select both month and year');
      return;
    }

    const startDate = `${selectedYear}-${selectedMonth}-01`;
    const lastDay = new Date(selectedYear, selectedMonth, 0).getDate();
    const endDate = `${selectedYear}-${selectedMonth}-${lastDay}`;

    setDateFilterModalOpen(false);

    const baseUrl = window.location.pathname;
    const newUrl = `${baseUrl}?start_date=${startDate}&end_date=${endDate}`;
    window.location.href = newUrl;
  };

  const exportData = async () => {
    const formatRadio = document.querySelector('input[name="exportFormat"]:checked');
    const format = formatRadio ? formatRadio.value : 'csv';
    const exportBtn = document.getElementById('exportBtn');

    if (selectedColumns.length === 0) {
      alert('Please select at least one column to export');
      return;
    }

    exportBtn.disabled = true;
    exportBtn.querySelector('span').style.display = 'none';
    exportBtn.querySelector('.btn-loading').style.display = 'block';

    const exportData = {
      table: currentTable,
      columns: selectedColumns,
      format: format,
      start_date: startDate,
      end_date: endDate
    };

    try {
      const response = await fetch('/api/export-data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(exportData)
      });
      
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${currentTable}_${startDate}_to_${endDate}.${format}`;
      a.click();
      window.URL.revokeObjectURL(url);
      setExportModalOpen(false);
    } catch (error) {
      console.error('Export error:', error);
      alert('Export failed. Please try again.');
    } finally {
      exportBtn.disabled = false;
      exportBtn.querySelector('span').style.display = 'block';
      exportBtn.querySelector('.btn-loading').style.display = 'none';
    }
  };

  return (
    <div className="dashboard-container" style={{ backgroundColor: '#1a1a1a' }}>
      <aside className="sidebar" style={{ backgroundColor: '#1a1a1a', display: 'flex !important', flexDirection: 'column !important', height: '100vh !important', overflow: 'hidden !important', padding: '0 !important' }}>
        
        <div className="sidebar-header" style={{ flexShrink: '0 !important', padding: '24px 20px 16px 20px !important', borderBottom: '1px solid rgba(255, 255, 255, 0.08) !important' }}>
          <div className="logo-text" style={{ textAlign: 'center !important' }}>
            <h1 style={{ fontSize: '18px !important', fontWeight: '950 !important', color: '#ffffff !important', margin: '0 !important', letterSpacing: '0.5px !important' }}>
              ScoreCard Dashboard
            </h1>
          </div>
        </div>

        <nav className="sidebar-nav" style={{ flex: '1 !important', padding: '16px 0 !important', overflowY: 'auto !important' }}>
          <div className="nav-section" style={{ marginBottom: '0 !important' }}>
            <div className="nav-title" style={{ fontSize: '10px !important', fontWeight: '600 !important', color: '#666 !important', textTransform: 'uppercase !important', letterSpacing: '1px !important', margin: '0 20px 12px 20px !important' }}>
              Navigation
            </div>

            <button 
              className={`nav-item ${activeSection === 'main' ? 'active' : ''}`}
              onClick={() => showSection('main')} 
              data-section="main"
              style={{ width: '100% !important', display: 'flex !important', alignItems: 'center !important', gap: '12px !important', padding: '12px 20px !important', border: 'none !important', cursor: 'pointer !important', transition: 'all 0.2s ease !important', fontSize: '13px !important', textAlign: 'left !important', marginBottom: '2px !important' }}>
              <i className="fas fa-tachometer-alt" style={{ width: '16px !important', fontSize: '14px !important' }}></i>
              <span>Dashboard</span>
            </button>

            <button 
              className={`nav-item ${activeSection === 'analytics' ? 'active' : ''}`}
              onClick={() => showSection('analytics')} 
              data-section="analytics"
              style={{ width: '100% !important', display: 'flex !important', alignItems: 'center !important', gap: '12px !important', padding: '12px 20px !important', border: 'none !important', cursor: 'pointer !important', transition: 'all 0.2s ease !important', fontSize: '13px !important', textAlign: 'left !important', marginBottom: '2px !important' }}>
              <i className="fas fa-chart-bar" style={{ width: '16px !important', fontSize: '14px !important' }}></i>
              <span>Closure & Starts</span>
            </button>

            <button 
              className={`nav-item ${activeSection === 'data' ? 'active' : ''}`}
              onClick={() => showSection('data')} 
              data-section="data"
              style={{ width: '100% !important', display: 'flex !important', alignItems: 'center !important', gap: '12px !important', padding: '12px 20px !important', border: 'none !important', cursor: 'pointer !important', transition: 'all 0.2s ease !important', fontSize: '13px !important', textAlign: 'left !important', marginBottom: '2px !important' }}>
              <i className="fas fa-database" style={{ width: '16px !important', fontSize: '14px !important' }}></i>
              <span>Data Export</span>
            </button>
          </div>
        </nav>

        <div className="sidebar-footer" style={{ flexShrink: '0 !important', padding: '16px 20px 8px 20px !important', borderTop: '1px solid rgba(255, 255, 255, 0.08) !important' }}>
          <div className="user-card" style={{ background: 'rgba(255, 255, 255, 0.03) !important', borderRadius: '8px !important', padding: '12px !important', marginBottom: '0 !important' }}>
            <div className="user-header" style={{ padding: '0 !important', marginBottom: '8px !important' }}>
              <div className="user-basic-info">
                <div className="user-name" style={{ fontSize: '13px !important', fontWeight: '600 !important', color: '#ffffff !important', marginBottom: '2px !important' }}>
                  {userData.user_name}
                </div>
                <div className="user-id" style={{ fontSize: '10px !important', color: '#9ca3af !important', fontFamily: 'monospace !important' }}>
                  ID: {userData.empid}
                </div>
              </div>
            </div>

            <div className="user-details" id="userDetails" style={{ padding: '0 !important', display: 'flex !important', flexDirection: 'column !important', gap: '4px !important' }}>
              <div className="detail-item" style={{ display: 'flex !important', justifyContent: 'space-between !important', alignItems: 'center !important', padding: '0 !important', fontSize: '10px !important' }}>
                <span className="detail-label" style={{ color: '#9ca3af !important', fontWeight: '500 !important' }}>Role:</span>
                <span className="detail-value" style={{ color: '#e5e7eb !important', fontWeight: '500 !important' }}>
                  {userData.role}
                </span>
              </div>
              <div className="detail-item" style={{ display: 'flex !important', justifyContent: 'space-between !important', alignItems: 'center !important', padding: '0 !important', fontSize: '10px !important' }}>
                <span className="detail-label" style={{ color: '#9ca3af !important', fontWeight: '500 !important' }}>Team:</span>
                <span className="detail-value" style={{ color: '#e5e7eb !important', fontWeight: '500 !important' }}>
                  {userData.team}
                </span>
              </div>
              <div className="detail-item" style={{ display: 'flex !important', justifyContent: 'space-between !important', alignItems: 'center !important', padding: '0 !important', fontSize: '10px !important' }}>
                <span className="detail-label" style={{ color: '#9ca3af !important', fontWeight: '500 !important' }}>Tenure:</span>
                <span className="detail-value" style={{ color: '#e5e7eb !important', fontWeight: '500 !important' }}>
                  {userData.tenure}
                </span>
              </div>
            </div>
          </div>
        </div>

        <div className="sidebar-bottom" style={{ flexShrink: '0 !important', padding: '0 20px 16px 20px !important' }}>
          <a href="/logout" className="standalone-logout" style={{ display: 'flex !important', alignItems: 'center !important', justifyContent: 'center !important', gap: '8px !important', width: '100% !important', padding: '12px 16px !important', background: 'linear-gradient(135deg, #ef4444, #dc2626) !important', color: 'white !important', textDecoration: 'none !important', borderRadius: '8px !important', fontWeight: '600 !important', fontSize: '12px !important', border: '1px solid rgba(239, 68, 68, 0.3) !important', boxShadow: '0 2px 4px rgba(239, 68, 68, 0.2) !important', transition: 'all 0.3s ease !important' }}>
            <i className="fas fa-sign-out-alt" style={{ fontSize: '12px !important', color: 'white !important' }}></i>
            <span className="text-primary">Log Out</span>
          </a>
        </div>
      </aside>

      <div className="dashboard-shell">
        <div className="main-wrapper">
          <header className="top-header">
            <div className="header-content">
              <button className="sidebar-toggle" onClick={toggleSidebar}>
                <i className="fas fa-bars"></i>
              </button>
              <div className="page-title">
                <h2 id="pageTitle">Dashboard Overview</h2>
                <p id="pageSubtitle">Monitor your key metrics and performance</p>
              </div>
              <div className="header-actions">
                <button className="refresh-btn" onClick={refreshDashboard}>
                  <i className="fas fa-sync-alt"></i>
                </button>
                <button className="all-time-btn" onClick={loadAllTimeData}>
                  <i className="fas fa-infinity"></i> All Time
                </button>
                <button className="date-filter-btn" onClick={openDateFilterModal}>
                  <i className="fas fa-calendar-alt"></i>
                </button>
                <input type="hidden" id="start_date" value={startDate} />
                <input type="hidden" id="end_date" value={endDate} />
                <input type="hidden" id="analytics_start_date" value={startDate} />
                <input type="hidden" id="analytics_end_date" value={endDate} />
              </div>
            </div>
          </header>

          <div id="alert-container" style={{ display: 'none' }}></div>

          <main className="dashboard-main">
            <div id="mainSection" className="dashboard-section" style={{ display: activeSection === 'main' ? 'block' : 'none' }}>
              <div className="stats-section">
                <div className="stats-grid">
                  <div className="stat-card" data-metric="submissions">
                    <div className="stat-info">
                      <div className="stat-label">Submissions</div>
                      <div className="stat-number">{analyticsData.cards.submissions.total}</div>
                    </div>
                    <div className="stat-chart" id="chart-submissions"></div>
                  </div>

                  <div className="stat-card" data-metric="client_submissions">
                    <div className="conversion-rate">
                      {((analyticsData.cards.client_submissions.total / analyticsData.cards.submissions.total * 100) || 0).toFixed(1)}%
                    </div>
                    <div className="stat-info">
                      <div className="stat-label">Client Submissions</div>
                      <div className="stat-number">{analyticsData.cards.client_submissions.total}</div>
                    </div>
                    <div className="stat-chart" id="chart-client-submissions"></div>
                  </div>

                  <div className="stat-card" data-metric="interviews">
                    <div className="conversion-rate">
                      {((analyticsData.cards.interviews.total / analyticsData.cards.submissions.total * 100) || 0).toFixed(1)}%
                    </div>
                    <div className="stat-info">
                      <div className="stat-label">Interviews</div>
                      <div className="stat-number">{analyticsData.cards.interviews.total}</div>
                    </div>
                    <div className="stat-chart" id="chart-interviews"></div>
                  </div>

                  <div className="stat-card" data-metric="closures">
                    <div className="conversion-rate">
                      {((analyticsData.cards.closures.total / analyticsData.cards.submissions.total * 100) || 0).toFixed(1)}%
                    </div>
                    <div className="stat-info">
                      <div className="stat-label">Closures</div>
                      <div className="stat-number">{analyticsData.cards.closures.total}</div>
                    </div>
                    <div className="stat-chart" id="chart-closures"></div>
                  </div>

                  <div className="stat-card" data-metric="starts">
                    <div className="conversion-rate">
                      {((analyticsData.cards.starts.total / analyticsData.cards.submissions.total * 100) || 0).toFixed(1)}%
                    </div>
                    <div className="stat-info">
                      <div className="stat-label">Starts</div>
                      <div className="stat-number">{analyticsData.cards.starts.total}</div>
                    </div>
                    <div className="stat-chart" id="chart-starts"></div>
                  </div>
                </div>
              </div>

              <div className="content-section">
                <div className="bottom-section">
                  <div className="charts-balanced-grid">
                    <div className="chart-container trend-tall">
                      <div className="chart-header">
                        <h3>Trend Analysis</h3>
                        <div className="chart-filters">
                          <select id="lineChartViewType" onChange={(e) => loadLineChartPeriodOptions(e.target.value)}>
                            <option value="daily">All Time</option>
                            <option value="monthly">Month-wise</option>
                          </select>
                          <select id="lineChartPeriod" onChange={updateLineChartView} style={{ display: 'none' }}>
                          </select>
                          <select id="lineChartWeek" onChange={updateLineChartView} style={{ display: 'none' }}>
                            <option value="all">All Weeks</option>
                            <option value="1">Week 1</option>
                            <option value="2">Week 2</option>
                            <option value="3">Week 3</option>
                            <option value="4">Week 4</option>
                          </select>
                        </div>
                      </div>
                      <div className="chart-content">
                        <div id="line-trend-chart" style={{ width: '100%', height: '240px' }}></div>
                      </div>
                    </div>

                    <div className="chart-container performance-tall">
                      <div className="chart-header">
                        <h3>Performance</h3>
                        <div className="chart-filters">
                          <select id="chartViewType" onChange={(e) => loadPeriodOptions(e.target.value)}>
                            <option value="yearly">Year-wise</option>
                            <option value="monthly">Month-wise</option>
                          </select>
                          <select id="chartPeriod" onChange={updateChartView}></select>
                        </div>
                      </div>
                      <div className="chart-content">
                        <div id="clustered-bar-chart" style={{ width: '100%', height: '240px' }}></div>
                      </div>
                    </div>

                    <div className="chart-container">
                      <div className="chart-header">
                        <h3>OutboundCalls</h3>
                      </div>
                      <div className="chart-content">
                        <div id="calls-pie-chart" style={{ width: '100%', height: '180px' }}></div>
                      </div>
                    </div>

                    <div className="chart-container calls-summary-card">
                      <div className="gauge-overlay">
                        <span className="gauge-title">Call Target</span>
                        <span id="achievement-badge" className="achievement-badge">🎯 Hit!</span>
                      </div>
                      <div className="chart-content">
                        <div id="gauge-chart" style={{ width: '100%', height: '140px' }}></div>
                      </div>
                    </div>

                    <div className="chart-container gauge-small">
                      <div className="chart-header">
                        <h3>Client Submissions Pattern</h3>
                      </div>
                      <div className="chart-content">
                        <div id="client-heatmap">Heatmap loading...</div>
                      </div>
                    </div>

                    <div className="chart-container chart-wide">
                      <div className="chart-content">
                        <div id="weekly-area-chart" style={{ width: '100%', height: '180px' }}></div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div id="dataSection" className="dashboard-section" style={{ display: activeSection === 'data' ? 'block' : 'none' }}>
              <div className="content-section">
                <div className="bottom-section">
                  <div className="table-section">
                    <div className="table-header">
                      <div className="table-controls">
                        <h3><i className="fas fa-table"></i> Data Records</h3>
                        <select id="tableSelector" onChange={(e) => setCurrentTable(e.target.value)}>
                          <option value="closure">Placements</option>
                          <option value="starts">Confirmations</option>
                        </select>
                      </div>
                      <div className="table-actions">
                        <button className="column-toggle-btn" onClick={() => setColumnModalOpen(true)}>
                          <i className="fas fa-columns"></i> Select Columns
                        </button>
                        <button className="export-btn" onClick={() => setExportModalOpen(true)}>
                          <i className="fas fa-download"></i> Export Data
                        </button>
                      </div>
                    </div>

                    <div className="column-selector-bar">
                      <div id="columnModal" className={`column-modal-overlay ${columnModalOpen ? 'show' : ''}`}>
                        <div className="column-modal">
                          <div className="modal-header">
                            <div className="modal-title">
                              <i className="fas fa-columns"></i>
                              <span>Select Columns</span>
                            </div>
                            <button className="modal-close" onClick={() => setColumnModalOpen(false)}>
                              <i className="fas fa-times"></i>
                            </button>
                          </div>
                          <div className="modal-body">
                            <div className="columns-grid" id="columnsGrid"></div>
                            <div className="selection-info">
                              <span id="selectedCount">0</span> of <span id="totalCount">0</span> columns selected
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="table-content">
                      <div id="tableContainer">
                        <table id="dataTable" className="data-table">
                          <thead id="tableHead"></thead>
                          <tbody id="tableBody"></tbody>
                        </table>
                      </div>
                      <div className="pagination-container">
                        <div className="pagination-info">
                          Showing <span id="recordsInfo">0-0 of 0</span> records
                        </div>
                        <div className="pagination-controls">
                          <button id="prevBtn" onClick={() => changePage(-1)}>Previous</button>
                          <span id="pageInfo">Page 1 of 1</span>
                          <button id="nextBtn" onClick={() => changePage(1)}>Next</button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div id="analyticsSection" className="dashboard-section" style={{ display: activeSection === 'analytics' ? 'block' : 'none', width: '75vw !important' }}>
              <div className="stats-section">
                <div className="stats-grid">
                  <div className="stat-card analytics-card">
                    <div className="stat-info">
                      <div className="stat-label">Last Closure Date</div>
                      <div className="stat-number" id="lastClosureDate">--</div>
                    </div>
                    <i className="fas fa-handshake analytics-icon"></i>
                  </div>
                  <div className="stat-card analytics-card">
                    <div className="stat-info">
                      <div className="stat-label">Last Start Date</div>
                      <div className="stat-number" id="lastStartDate">--</div>
                    </div>
                    <i className="fas fa-rocket analytics-icon"></i>
                  </div>
                  <div className="stat-card analytics-card">
                    <div className="stat-info">
                      <div className="stat-label">Total Placements</div>
                      <div className="stat-number" id="totalClosures">--</div>
                    </div>
                    <i className="fas fa-trophy analytics-icon"></i>
                  </div>
                  <div className="stat-card analytics-card">
                    <div className="stat-info">
                      <div className="stat-label">Total Confirmations</div>
                      <div className="stat-number" id="totalStarts">--</div>
                    </div>
                    <i className="fas fa-play analytics-icon"></i>
                  </div>
                  <div className="stat-card analytics-card margin-hover-card" id="marginCard">
                    <div className="stat-info">
                      <div className="stat-label">Margin Analysis</div>
                      <div className="stat-number" id="marginAvgDisplay">--</div>
                      <div className="stat-desc">Average margin</div>
                    </div>
                    <div className="margin-mini-chart" id="marginMiniChart" style={{ position: 'absolute', bottom: '10px', right: '15px', width: '70px', height: '35px' }}></div>
                    <i className="fas fa-dollar-sign analytics-icon"></i>
                    <div className="margin-tooltip" id="marginTooltip">
                      <div className="tooltip-item">
                        <span className="tooltip-label">Highest:</span>
                        <span className="tooltip-value" id="tooltipHighest">--</span>
                      </div>
                      <div className="tooltip-item">
                        <span className="tooltip-label">Lowest:</span>
                        <span className="tooltip-value" id="tooltipLowest">--</span>
                      </div>
                      <div className="tooltip-item">
                        <span className="tooltip-label">Total Deals:</span>
                        <span className="tooltip-value" id="tooltipDeals">--</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="content-section">
                <div className="bottom-section">
                  <div className="analytics-bento-grid">
                    <div className="analytics-col-1">
                      <div className="chart-container">
                        <div className="chart-header">
                          <h3><i className="fas fa-chart-bar"></i> Margin Analysis</h3>
                        </div>
                        <div className="chart-content">
                          <div id="margin-chart" style={{ width: '100%', height: '100%' }}>Margin data will appear here</div>
                        </div>
                      </div>

                      <div className="chart-container">
                        <div className="chart-header">
                          <h3><i className="fas fa-source-fork"></i> Source Wise</h3>
                        </div>
                        <div className="chart-content">
                          <div id="source-wise-chart" style={{ width: '100%', height: '100%' }}></div>
                        </div>
                      </div>
                    </div>

                    <div className="analytics-col-2">
                      <div className="chart-container">
                        <div className="chart-header">
                          <h3><i className="fas fa-chart-line"></i> Closures vs Starts Trend</h3>
                        </div>
                        <div className="chart-content">
                          <div id="trend-chart" style={{ width: '100%', height: '100%' }}></div>
                        </div>
                      </div>
                      <div style={{ height: '30%', padding: '8px', background: '#f8f9fa', borderRadius: '6px', marginTop: '5px' }}>
                        <div style={{ fontSize: '10px', color: '#666', marginBottom: '4px' }}>Team Ranking</div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px' }}>
                          <span><strong>Rank:</strong> <span id="miniRank">#5 of 7</span></span>
                          <span><strong>Closures:</strong> <span id="miniClosures">160 🟢</span></span>
                        </div>
                        <div style={{ fontSize: '10px', color: '#666', marginTop: '3px' }}>
                          Last closure: <span id="daysSince">3 days ago</span>
                        </div>
                      </div>

                      <div id="geo-wise-table" style={{ width: '100%', height: '100%' }}>Loading GEO data...</div>
                    </div>

                    <div className="analytics-col-3">
                      <div className="chart-container">
                        <div className="chart-header">
                          <h3><i className="fas fa-users"></i> Client Wise</h3>
                        </div>
                        <div className="chart-content">
                          <div id="client-wise-chart" style={{ width: '100%', height: '100%' }}></div>
                        </div>
                      </div>

                      <div className="chart-container">
                        <div className="chart-header">
                          <h3><i className="fas fa-user-tie"></i> Manager Wise</h3>
                        </div>
                        <div className="chart-content">
                          <div id="client-manager-chart" style={{ width: '100%', height: '100%' }}></div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {exportModalOpen && (
              <div id="exportModal" className="modal-overlay">
                <div className="modal-container">
                  <div className="modal-header">
                    <div className="modal-title">
                      <div className="export-icon">
                        <i className="fas fa-download"></i>
                      </div>
                      <div>
                        <h3>Export Data</h3>
                        <p>Customize your data export</p>
                      </div>
                    </div>
                    <button className="close-btn" onClick={() => setExportModalOpen(false)}>
                      <i className="fas fa-times"></i>
                    </button>
                  </div>

                  <div className="modal-body">
                    <div className="section">
                      <div className="section-header">
                        <i className="fas fa-file-alt"></i>
                        <h4>Choose Format</h4>
                      </div>
                      <div className="format-options">
                        <label className="format-card active" data-format="csv">
                          <input type="radio" name="exportFormat" value="csv" defaultChecked />
                          <div className="format-content">
                            <i className="fas fa-file-csv"></i>
                            <span className="format-name">CSV</span>
                            <span className="format-desc">Comma-separated values</span>
                          </div>
                        </label>
                        <label className="format-card" data-format="excel">
                          <input type="radio" name="exportFormat" value="excel" />
                          <div className="format-content">
                            <i className="fas fa-file-excel"></i>
                            <span className="format-name">Excel</span>
                            <span className="format-desc">Microsoft Excel file</span>
                          </div>
                        </label>
                      </div>
                    </div>

                    <div className="section">
                      <div className="section-header">
                        <i className="fas fa-columns"></i>
                        <h4>Select Columns</h4>
                        <div className="column-actions">
                          <button type="button" className="select-all-btn" onClick={() => {
                            const checkboxes = document.querySelectorAll('#columnsGrid input[type="checkbox"]');
                            checkboxes.forEach(cb => cb.checked = true);
                            setSelectedColumns([...allColumns]);
                            updateSelectedCount();
                          }}>
                            <i className="fas fa-check-double"></i> Select All
                          </button>
                          <button type="button" className="clear-all-btn" onClick={() => {
                            const checkboxes = document.querySelectorAll('#columnsGrid input[type="checkbox"]');
                            checkboxes.forEach(cb => cb.checked = false);
                            setSelectedColumns([]);
                            updateSelectedCount();
                          }}>
                            <i className="fas fa-times"></i> Clear All
                          </button>
                        </div>
                      </div>
                      <div className="columns-container">
                        <div className="search-box">
                          <i className="fas fa-search"></i>
                          <input type="text" id="columnSearch" placeholder="Search columns..." onChange={(e) => {
                            const searchTerm = e.target.value.toLowerCase();
                            const labels = document.querySelectorAll('#columnsGrid label');
                            labels.forEach(label => {
                              const columnName = label.textContent.toLowerCase();
                              label.style.display = columnName.includes(searchTerm) ? 'flex' : 'none';
                            });
                          }} />
                        </div>
                        <div className="columns-grid" id="columnsGrid">
                          {allColumns.map(col => (
                            <label key={col}>
                              <input 
                                type="checkbox" 
                                defaultChecked={selectedColumns.includes(col)} 
                                value={col} 
                                onChange={(e) => {
                                  if (e.target.checked) {
                                    setSelectedColumns([...selectedColumns, col]);
                                  } else {
                                    setSelectedColumns(selectedColumns.filter(c => c !== col));
                                  }
                                  updateSelectedCount();
                                }}
                              />
                              <span>{col}</span>
                            </label>
                          ))}
                        </div>
                        <div className="selected-count">
                          <span id="selectedCount">{selectedColumns.length}</span> columns selected
                        </div>
                      </div>
                    </div>

                    <div className="section">
                      <div className="section-header">
                        <i className="fas fa-eye"></i>
                        <h4>Export Preview</h4>
                      </div>
                      <div className="preview-info">
                        <div className="info-item">
                          <span className="info-label">Table:</span>
                          <span className="info-value" id="previewTable">{currentTable === 'closure' ? 'Placements' : 'Confirmations'}</span>
                        </div>
                        <div className="info-item">
                          <span className="info-label">Rows:</span>
                          <span className="info-value" id="previewRows">{currentData.total_records || 0}</span>
                        </div>
                        <div className="info-item">
                          <span className="info-label">Format:</span>
                          <span className="info-value" id="previewFormat">CSV</span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="modal-footer">
                    <button className="btn-secondary" onClick={() => setExportModalOpen(false)}>
                      <i className="fas fa-times"></i> Cancel
                    </button>
                    <button className="btn-primary" onClick={exportData} id="exportBtn">
                      <i className="fas fa-download"></i>
                      <span>Export Data</span>
                      <div className="btn-loading" style={{ display: 'none' }}>
                        <i className="fas fa-spinner fa-spin"></i>
                      </div>
                    </button>
                  </div>
                </div>
              </div>
            )}

            {dateFilterModalOpen && (
              <div id="dateFilterModal" className="date-modal-overlay">
                <div className="date-modal-container">
                  <div className="date-modal-header">
                    <h4>Select Date Range</h4>
                    <button className="date-modal-close" onClick={() => setDateFilterModalOpen(false)}>
                      <i className="fas fa-times"></i>
                    </button>
                  </div>
                  <div className="date-modal-body">
                    <div className="date-input-group">
                      <label htmlFor="modal_month">Month</label>
                      <select id="modal_month" className="month-select">
                        <option value="01">January</option>
                        <option value="02">February</option>
                        <option value="03">March</option>
                        <option value="04">April</option>
                        <option value="05">May</option>
                        <option value="06">June</option>
                        <option value="07">July</option>
                        <option value="08">August</option>
                        <option value="09">September</option>
                        <option value="10">October</option>
                        <option value="11">November</option>
                        <option value="12">December</option>
                      </select>
                    </div>
                    <div className="date-input-group">
                      <label htmlFor="modal_year">Year</label>
                      <select id="modal_year" className="year-select"></select>
                    </div>
                    <div className="date-presets">
                      <button className="preset-btn" onClick={(e) => {
                        e.preventDefault();
                        const now = new Date();
                        document.getElementById('modal_month').value = (now.getMonth() + 1).toString().padStart(2, '0');
                        document.getElementById('modal_year').value = now.getFullYear();
                      }}>
                        <i className="fas fa-calendar-day"></i> Current Month
                      </button>
                      <button className="preset-btn" onClick={(e) => {
                        e.preventDefault();
                        const now = new Date();
                        now.setMonth(now.getMonth() - 1);
                        document.getElementById('modal_month').value = (now.getMonth() + 1).toString().padStart(2, '0');
                        document.getElementById('modal_year').value = now.getFullYear();
                      }}>
                        <i className="fas fa-calendar-week"></i> Last Month
                      </button>
                      <button className="preset-btn" onClick={(e) => {
                        e.preventDefault();
                        const now = new Date();
                        now.setMonth(now.getMonth() - 2);
                        document.getElementById('modal_month').value = (now.getMonth() + 1).toString().padStart(2, '0');
                        document.getElementById('modal_year').value = now.getFullYear();
                      }}>
                        <i className="fas fa-calendar-alt"></i> Last 3 Months
                      </button>
                    </div>
                  </div>
                  <div className="date-modal-footer">
                    <button className="btn-cancel" onClick={() => setDateFilterModalOpen(false)}>Cancel</button>
                    <button className="btn-apply" onClick={applyDateFilterFromModal}>Apply Filter</button>
                  </div>
                </div>
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
};

const App = () => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    checkAuth();
  }, []);

  const checkAuth = async () => {
    try {
      const response = await fetch('/api/check-auth');
      if (response.ok) {
        setIsAuthenticated(true);
      }
    } catch (error) {
      console.log('Not authenticated');
    } finally {
      setLoading(false);
    }
  };

  const handleLoginSuccess = (userData) => {
    setIsAuthenticated(true);
  };

  if (loading) {
    return <div>Loading...</div>;
  }

  return (
    <Router>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={
          isAuthenticated ? <Dashboard /> : <Navigate to="/login" />
        } />
        <Route path="/" element={<Navigate to="/dashboard" />} />
      </Routes>
    </Router>
  );
};

export default App;