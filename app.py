from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from mysql.connector import Error
import pandas as pd
import plotly.graph_objs as go
import plotly.utils
import json
from datetime import datetime, timedelta
import hashlib
from flask import make_response

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'  # Change this to a random secret key

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': 'all_data_file',
    'user': 'root',
    'password': 'Admin@123',
    'port': 3306
}

def get_db_connection():
    """Create database connection"""
    try:
        connection = mysql.connector.connect(
            **DB_CONFIG,
            autocommit=True,
            use_unicode=True,
            charset='utf8'
        )
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def authenticate_user(email, empid):
    """Authenticate user with email and empid"""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            cursor = connection.cursor(dictionary=True, buffered=True)
            
            # Get user data with DOJ from employee_data table
            query = """
            SELECT m.emp_id, m.employee_name, m.email_id, m.role, m.team_name,
                   e.doj
            FROM master_table m
            LEFT JOIN employee_data e ON m.emp_id = e.emp_id
            WHERE m.email_id = %s AND m.emp_id = %s 
            LIMIT 1
            """
            cursor.execute(query, (email, empid))
            user = cursor.fetchone()
            
            # Debug: Print what we got
            print(f"DEBUG - User query result: {user}")
            
            if user:
                doj = user.get('doj')
                print(f"DEBUG - DOJ value: {doj}, type: {type(doj)}")
                
                if doj:
                    # Calculate tenure
                    from datetime import datetime, date
                    
                    # Handle different date types
                    if isinstance(doj, str):
                        try:
                            doj = datetime.strptime(doj, '%Y-%m-%d').date()
                        except ValueError:
                            try:
                                doj = datetime.strptime(doj, '%Y-%m-%d %H:%M:%S').date()
                            except ValueError:
                                print(f"ERROR - Could not parse DOJ string: {doj}")
                                user['tenure'] = 'Invalid Date'
                                return user
                    elif isinstance(doj, datetime):
                        doj = doj.date()
                    
                    today = datetime.now().date()
                    tenure_days = (today - doj).days
                    
                    if tenure_days < 0:
                        user['tenure'] = 'Future Date'
                    else:
                        tenure_years = tenure_days // 365
                        tenure_months = (tenure_days % 365) // 30
                        
                        print(f"DEBUG - Tenure calculation: {tenure_days} days = {tenure_years}y {tenure_months}m")
                        user['tenure'] = f"{tenure_years}y {tenure_months}m"
                else:
                    print("DEBUG - DOJ is None or empty")
                    user['tenure'] = 'No DOJ Data'
            else:
                print("DEBUG - No user found")
                return None
                
            return user
            
    except Exception as e:
        print(f"Auth error: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

def get_employee_data(empid, start_date=None, end_date=None):
    """Get employee data for analytics"""
    connection = None
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            # Base query for master_table
            query = "SELECT * FROM master_table WHERE emp_id = %s"
            params = [empid]
            
            # Add date filtering if provided
            if start_date and end_date:
                query += " AND date BETWEEN %s AND %s"
                params.extend([start_date, end_date])
            
            query += " ORDER BY date DESC"
            
            print(f"Query: {query}")
            print(f"Params: {params}")
            
            # Load data into pandas DataFrame using connection directly (suppress warning)
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                df = pd.read_sql(query, connection, params=params)
            
            print(f"Loaded {len(df)} records for employee {empid}")
            if len(df) > 0:
                print("Date range:", df['date'].min(), "to", df['date'].max())
                print("Sample data:", df[['date', 'submission', 'client_submissions']].head().to_string())
            else:
                print("No data found for this employee and date range")
            
            return df
            
    except Error as e:
        print(f"Error fetching employee data: {e}")
        return pd.DataFrame()
    finally:
        if connection and connection.is_connected():
            connection.close()

def create_simple_chart_data(df):
    """Create simple chart data without external modules"""
    if df.empty:
        return {
            'yearly_data': [],
            'monthly_data': [],
            'weekly_data': []
        }
    
    # Ensure date column is datetime
    df['date'] = pd.to_datetime(df['date'])
    
    # YEARLY DATA (Jan to Dec)
    df['year'] = df['date'].dt.year
    df['month_name'] = df['date'].dt.strftime('%b')  # Jan, Feb, Mar, etc.
    df['year_month'] = df['date'].dt.to_period('M').astype(str)
    
    yearly_grouped = df.groupby(['year', 'month_name', 'year_month']).agg({
        'submission': 'sum',
        'client_submissions': 'sum',
        'interviewer_schedules': 'sum'
    }).reset_index()
    
    # MONTHLY DATA (Week 1, Week 2, Week 3, Week 4)
    df['week_of_month'] = df['date'].apply(lambda x: f"Week {((x.day - 1) // 7) + 1}")
    
    monthly_grouped = df.groupby(['year_month', 'week_of_month']).agg({
        'submission': 'sum',
        'client_submissions': 'sum',
        'interviewer_schedules': 'sum'
    }).reset_index()
    
    # WEEKLY DATA (Mon, Tue, Wed, Thu, Fri, Sat, Sun)
    df['week_start'] = df['date'].dt.to_period('W').dt.start_time.dt.strftime('%Y-%m-%d')
    df['day_name'] = df['date'].dt.day_name()
    
    weekly_grouped = df.groupby(['week_start', 'day_name']).agg({
        'submission': 'sum',
        'client_submissions': 'sum',
        'interviewer_schedules': 'sum'
    }).reset_index()
    
    # Format YEARLY data
    yearly_data = []
    for year in yearly_grouped['year'].unique():
        year_data = yearly_grouped[yearly_grouped['year'] == year]
        months_data = []
        
        # Ensure all 12 months are present
        all_months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                     'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        
        for month in all_months:
            month_row = year_data[year_data['month_name'] == month]
            if not month_row.empty:
                row = month_row.iloc[0]
                months_data.append({
                    'month': month,
                    'submissions': int(row['submission']),
                    'client_submissions': int(row['client_submissions']),
                    'interviews': int(row['interviewer_schedules'])
                })
            else:
                months_data.append({
                    'month': month,
                    'submissions': 0,
                    'client_submissions': 0,
                    'interviews': 0
                })
        
        yearly_data.append({
            'year': str(year),
            'months': months_data
        })
    
    # Format MONTHLY data  
    monthly_data = []
    for month in monthly_grouped['year_month'].unique():
        month_data = monthly_grouped[monthly_grouped['year_month'] == month]
        weeks_data = []
        
        # Ensure all weeks are present (1-5, as months can have up to 5 weeks)
        for week_num in range(1, 6):
            week_name = f"Week {week_num}"
            week_row = month_data[month_data['week_of_month'] == week_name]
            if not week_row.empty:
                row = week_row.iloc[0]
                weeks_data.append({
                    'week': week_name,
                    'submissions': int(row['submission']),
                    'client_submissions': int(row['client_submissions']),
                    'interviews': int(row['interviewer_schedules'])
                })
            else:
                weeks_data.append({
                    'week': week_name,
                    'submissions': 0,
                    'client_submissions': 0,
                    'interviews': 0
                })
        
        monthly_data.append({
            'month': month,
            'weeks': weeks_data
        })
    
    # Format WEEKLY data
    weekly_data = []
    day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    
    for week in weekly_grouped['week_start'].unique():
        week_data = weekly_grouped[weekly_grouped['week_start'] == week]
        days_data = []
        
        # Ensure all days are present
        for day in day_order:
            day_row = week_data[week_data['day_name'] == day]
            if not day_row.empty:
                row = day_row.iloc[0]
                days_data.append({
                    'day': day,
                    'submissions': int(row['submission']),
                    'client_submissions': int(row['client_submissions']),
                    'interviews': int(row['interviewer_schedules'])
                })
            else:
                days_data.append({
                    'day': day,
                    'submissions': 0,
                    'client_submissions': 0,
                    'interviews': 0
                })
        
        weekly_data.append({
            'week_start': week,
            'week_label': f"Week of {week}",
            'days': days_data
        })
    
    return {
        'yearly_data': yearly_data,
        'monthly_data': monthly_data,
        'weekly_data': weekly_data
    }

def create_line_chart_data(df, start_date, end_date):
    """Create daily line chart data for submissions and client submissions"""
    if df.empty:
        return {
            'dates': [],
            'submissions': [],
            'client_submissions': []
        }
    
    # Ensure date column is datetime
    df['date'] = pd.to_datetime(df['date'])
    
    # Create date range from start to end
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    
    # Group by date and sum daily values
    daily_data = df.groupby('date').agg({
        'submission': 'sum',
        'client_submissions': 'sum'
    }).reset_index()
    
    # Create complete date range
    date_range = pd.date_range(start=start_dt, end=end_dt, freq='D')
    complete_df = pd.DataFrame({'date': date_range})
    
    # Merge with actual data
    complete_df = complete_df.merge(daily_data, on='date', how='left')
    complete_df = complete_df.fillna(0)
    
    # Format for frontend
    dates = complete_df['date'].dt.strftime('%Y-%m-%d').tolist()
    submissions = complete_df['submission'].astype(int).tolist()
    client_submissions = complete_df['client_submissions'].astype(int).tolist()
    print("Formatted dates:", dates[:3])  # Debug line

    return {
        'dates': dates,
        'submissions': submissions,
        'client_submissions': client_submissions
    }

def generate_analytics(df):
    """Generate analytics from employee data"""
    from datetime import datetime
    import calendar
    
    if df.empty:
        # Return zero data for all months Jan to current
        current_date = datetime.now()
        current_year = current_date.year
        current_month = current_date.month
        
        all_months = []
        for month in range(1, current_month + 1):
            month_period = f"{current_year}-{month:02d}"
            all_months.append(month_period)
            
        empty_monthly = [{'month': month, 'value': 0} for month in all_months]
        return {
            'total_records': 0,
            'cards': {
                'submissions': {'total': 0, 'monthly': empty_monthly},
                'client_submissions': {'total': 0, 'monthly': empty_monthly},
                'interviews': {'total': 0, 'monthly': empty_monthly},
                'closures': {'total': 0, 'monthly': empty_monthly},
                'starts': {'total': 0, 'monthly': empty_monthly}
            }
        }
    
    # Process actual data
    print(f"Processing {len(df)} records")
    print("Data columns:", df.columns.tolist())
    print("Date range in data:", df['date'].min(), "to", df['date'].max())
    
    # Ensure date column is datetime
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        
        # Get the actual year from the data (not hardcoded 2024)
        data_years = df['date'].dt.year.unique()
        print("Years in data:", data_years)
        
        # Use the most recent year in the data, or current year
        target_year = max(data_years) if len(data_years) > 0 else datetime.now().year
        current_date = datetime.now()
        current_month = current_date.month if target_year == current_date.year else 12
        
        print(f"Target year: {target_year}, showing months 1 to {current_month}")
        
        # Filter for target year and create month period
        df_year = df[df['date'].dt.year == target_year].copy()
        df_year['month_period'] = df_year['date'].dt.strftime('%Y-%m')
        
        print(f"Records in {target_year}: {len(df_year)}")
        if len(df_year) > 0:
            print("Month periods found:", df_year['month_period'].unique())
    
    # Convert closure to numeric
    df_year['closure_numeric'] = 0
    if 'closure' in df_year.columns:
        df_year['closure_numeric'] = pd.to_numeric(df_year['closure'], errors='coerce').fillna(0)
    
    # Calculate totals for each metric
    cards = {
        'submissions': {
            'total': int(df_year['submission'].sum()) if 'submission' in df_year.columns else 0,
            'monthly': []
        },
        'client_submissions': {
            'total': int(df_year['client_submissions'].sum()) if 'client_submissions' in df_year.columns else 0,
            'monthly': []
        },
        'interviews': {
            'total': int(df_year['interviewer_schedules'].sum()) if 'interviewer_schedules' in df_year.columns else 0,
            'monthly': []
        },
        'closures': {
            'total': int(df_year['closure_numeric'].sum()),
            'monthly': []
        },
        'starts': {
            'total': int(df_year['starts'].sum()) if 'starts' in df_year.columns else 0,
            'monthly': []
        }
    }
    
    print("Totals calculated:", {k: v['total'] for k, v in cards.items()})
    
    # Create all months from January to current month for target year
    all_months = []
    for month in range(1, current_month + 1):
        month_period = f"{target_year}-{month:02d}"
        all_months.append(month_period)
    
    print("All months to show:", all_months)
    
    # Generate monthly data
    if len(df_year) > 0:
        # Group by month and sum the actual values
        monthly_data = df_year.groupby('month_period').agg({
            'submission': 'sum',
            'client_submissions': 'sum', 
            'interviewer_schedules': 'sum',
            'closure_numeric': 'sum',
            'starts': 'sum'
        }).reset_index()
        
        print("Monthly aggregation:")
        for _, row in monthly_data.iterrows():
            print(f"  {row['month_period']}: submissions={row['submission']}, client_sub={row['client_submissions']}")
        
        # Create complete month range DataFrame
        complete_monthly = pd.DataFrame({'month_period': all_months})
        complete_monthly = complete_monthly.merge(monthly_data, on='month_period', how='left')
        # Handle the FutureWarning by using infer_objects
        complete_monthly = complete_monthly.fillna(0).infer_objects(copy=False)
        
        # Convert to list of dicts
        cards['submissions']['monthly'] = [
            {'month': row['month_period'], 'value': int(row['submission'])} 
            for _, row in complete_monthly.iterrows()
        ]
        
        cards['client_submissions']['monthly'] = [
            {'month': row['month_period'], 'value': int(row['client_submissions'])} 
            for _, row in complete_monthly.iterrows()
        ]
        
        cards['interviews']['monthly'] = [
            {'month': row['month_period'], 'value': int(row['interviewer_schedules'])} 
            for _, row in complete_monthly.iterrows()
        ]
        
        cards['starts']['monthly'] = [
            {'month': row['month_period'], 'value': int(row['starts'])} 
            for _, row in complete_monthly.iterrows()
        ]
        
        cards['closures']['monthly'] = [
            {'month': row['month_period'], 'value': int(row['closure_numeric'])} 
            for _, row in complete_monthly.iterrows()
        ]
    else:
        # No data for target year, fill with zeros
        empty_monthly = [{'month': month, 'value': 0} for month in all_months]
        for card in cards.values():
            card['monthly'] = empty_monthly
    
    print("Final monthly data sample:", cards['submissions']['monthly'][:3])
    
    return {
        'total_records': len(df),
        'cards': cards
    }

def get_analytics_metrics(empid, start_date, end_date):
    """Get analytics metrics for closures and starts"""
    connection = get_db_connection()
    
    try:
        # Get last dates
        last_closure_query = "SELECT MAX(Date) as last_date FROM closure WHERE `Employee ID` = %s"
        last_start_query = "SELECT MAX(Start_Date) as last_date FROM starts WHERE Employee_ID = %s"
        
        last_closure = pd.read_sql(last_closure_query, connection, params=[empid])
        last_start = pd.read_sql(last_start_query, connection, params=[empid])
        
        # Get totals
        total_closure_query = "SELECT COUNT(*) as count FROM closure WHERE `Employee ID` = %s"
        total_start_query = "SELECT COUNT(*) as count FROM starts WHERE Employee_ID = %s"
        
        if start_date and end_date:
            total_closure_query += " AND Date BETWEEN %s AND %s"
            total_start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params = [empid, start_date, end_date]
            start_params = [empid, start_date, end_date]
        else:
            closure_params = [empid]
            start_params = [empid]
        
        total_closures = pd.read_sql(total_closure_query, connection, params=closure_params)
        total_starts = pd.read_sql(total_start_query, connection, params=start_params)
        
        total_closure_count = int(total_closures.iloc[0]['count'])
        total_start_count = int(total_starts.iloc[0]['count'])
        
        return {
            'last_closure_date': last_closure.iloc[0]['last_date'].strftime('%Y-%m-%d') if pd.notna(last_closure.iloc[0]['last_date']) else 'No data',
            'last_start_date': last_start.iloc[0]['last_date'].strftime('%Y-%m-%d') if pd.notna(last_start.iloc[0]['last_date']) else 'No data',
            'total_closures': total_closure_count,
            'total_starts': total_start_count,
            'conversion_rate': round((total_start_count / total_closure_count * 100) if total_closure_count > 0 else 0, 1)
        }
        
    except Exception as e:
        print(f"Analytics metrics error: {e}")
        return {
            'last_closure_date': 'Error',
            'last_start_date': 'Error', 
            'total_closures': 0,
            'total_starts': 0,
            'conversion_rate': 0
        }
    finally:
        if connection:
            connection.close()


@app.route('/api/analytics-data')
def get_analytics_data_api():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    df = get_employee_data(empid, start_date, end_date)
    analytics = generate_analytics(df)
    
    return jsonify(analytics)

def get_analytics_trend_data(empid, start_date, end_date):
    """Get trend data for closures vs starts - FIXED VERSION"""
    connection = get_db_connection()
    
    try:
        # Get monthly closure data - FIX: Use string empid and proper grouping
        closure_query = """
        SELECT DATE_FORMAT(Date, '%Y-%m') as month, COUNT(*) as closures
        FROM closure 
        WHERE `Employee ID` = %s
        """
        closure_params = [str(empid)]  # FIX: Convert to string
        
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
        
        closure_query += " GROUP BY DATE_FORMAT(Date, '%Y-%m') ORDER BY month"
        
        # Get monthly starts data - FIX: Use correct column name
        start_query = """
        SELECT DATE_FORMAT(Start_Date, '%Y-%m') as month, COUNT(*) as starts
        FROM starts 
        WHERE Employee_ID = %s
        """
        start_params = [str(empid)]  # FIX: Convert to string
        
        if start_date and end_date:
            start_query += " AND Start_Date BETWEEN %s AND %s"
            start_params.extend([start_date, end_date])
        
        start_query += " GROUP BY DATE_FORMAT(Start_Date, '%Y-%m') ORDER BY month"
        
        print(f"DEBUG - Closure query: {closure_query}")
        print(f"DEBUG - Closure params: {closure_params}")
        
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        print(f"DEBUG - Closure results: {len(closure_df)} rows")
        print(f"DEBUG - Closure data: {closure_df.to_dict('records')}")
        print(f"DEBUG - Start results: {len(start_df)} rows")
        start_df = pd.read_sql(start_query, connection, params=start_params)
        print(f"DEBUG - Start query params: {start_params}")
        print(f"DEBUG - Start DF: {start_df.to_dict('records')}")
        
        # Handle empty results
        if closure_df.empty and start_df.empty:
            return {
                'traces': [],
                'layout': {
                    'title': 'No Data Available',
                    'height': 400
                },
                'config': {'displayModeBar': False}
            }
        
        # Create complete month range
        all_months = set()
        if not closure_df.empty:
            all_months.update(closure_df['month'].tolist())
        if not start_df.empty:
            all_months.update(start_df['month'].tolist())
        
        months = sorted(list(all_months))
        
        # Create traces
        traces = []
        
        if not closure_df.empty:
            closure_dict = dict(zip(closure_df['month'], closure_df['closures']))
            closure_values = [closure_dict.get(month, 0) for month in months]
            
            traces.append({
                'name': 'Closures',
                'x': months,
                'y': closure_values,
                'type': 'scatter',
                'mode': 'lines+markers',
                'line': {'color': '#e74c3c', 'width': 3},
                'marker': {'color': '#e74c3c', 'size': 8},
                'hovertemplate': '<b>%{x}</b><br>Closures: %{y}<extra></extra>'
            })
        
        if not start_df.empty:
            start_dict = dict(zip(start_df['month'], start_df['starts']))
            start_values = [start_dict.get(month, 0) for month in months]
            
            traces.append({
                'name': 'Starts',
                'x': months,
                'y': start_values,
                'type': 'scatter',
                'mode': 'lines+markers',
                'line': {'color': '#27ae60', 'width': 3},
                'marker': {'color': '#27ae60', 'size': 8},
                'hovertemplate': '<b>%{x}</b><br>Starts: %{y}<extra></extra>'
            })
        
        layout = {
            'title': {
                'text': 'Closures vs Starts Trend',
                'font': {'size': 16, 'family': 'Inter, sans-serif'},
                'x': 0.5,
                'xanchor': 'center'
            },
            'height': 400,
            'margin': {'t': 60, 'r': 30, 'b': 50, 'l': 50},
            'font': {'size': 12, 'family': 'Inter, sans-serif'},
            'xaxis': {
                'title': {'text': 'Month', 'font': {'size': 12}},
                'gridcolor': 'rgba(0,0,0,0.1)',
                'showgrid': True
            },
            'yaxis': {
                'gridcolor': 'rgba(0,0,0,0.1)',
                'showgrid': True,
                'rangemode': 'tozero'
            },
            'legend': {
                'orientation': 'h',
                'y': -0.15,
                'x': 0.5,
                'xanchor': 'center'
            },
            'hovermode': 'x unified',
            'paper_bgcolor': 'rgba(0,0,0,0)',
            'plot_bgcolor': 'rgba(0,0,0,0)'
        }
        
        return {
            'traces': traces,
            'layout': layout,
            'config': {'displayModeBar': False, 'responsive': True}
        }
        
    except Exception as e:
        print(f"Analytics trend error: {e}")
        return {
            'traces': [],
            'layout': {
                'title': 'Error Loading Data',
                'height': 400
            },
            'config': {'displayModeBar': False}
        }
    finally:
        if connection:
            connection.close()
def get_calls_pie_data(empid, start_date, end_date):
    """Get outbound calls pie chart data"""
    connection = None
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            query = """
            SELECT 
                SUM(total_outbound_calls_connected) as total_calls,
                SUM(outbound_calls_gt_1min) as long_calls,
                SUM(total_outbound_calls_not_connected) as failed_calls,
                AVG(TIME_TO_SEC(total_outbound_duration)) as avg_duration_sec,
                COUNT(DISTINCT date) as active_days
            FROM master_table 
            WHERE emp_id = %s AND date BETWEEN %s AND %s
            """
            
            df = pd.read_sql(query, connection, params=[empid, start_date, end_date])
            
            if df.empty or df.iloc[0]['total_calls'] == 0:
                return {'labels': [], 'values': [], 'colors': []}
            
            row = df.iloc[0]
            total_calls = int(row['total_calls'])
            long_calls = int(row['long_calls'])
            short_calls = total_calls - long_calls
            failed_calls = int(row['failed_calls'] or 0)
            avg_duration = round(row['avg_duration_sec'] or 0, 1)
            daily_avg = round(total_calls / max(row['active_days'], 1), 1)
            success_rate = round((total_calls / (total_calls + failed_calls)) * 100, 1) if (total_calls + failed_calls) > 0 else 0
            
            return {
                'labels': ['Short Calls (<1 min)', 'Long Calls (≥1 min)'],
                'values': [short_calls, long_calls],
                'colors': ['#E74C3C', '#2ECC71'],
                'total': total_calls,
                'avg_duration': avg_duration,
                'daily_avg': daily_avg,
                'success_rate': success_rate
            }
            
    except Error as e:
        print(f"Error fetching calls data: {e}")
        return {'labels': [], 'values': [], 'colors': []}
    finally:
        if connection and connection.is_connected():
            connection.close()

def get_target_vs_actual_data(empid, start_date, end_date):
    """Get target vs actual calls data - Daily targets"""
    connection = None
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            query = """
            SELECT 
                date,
                SUM(total_outbound_calls_connected) as actual_calls
            FROM master_table 
            WHERE emp_id = %s AND date BETWEEN %s AND %s
            GROUP BY date
            ORDER BY date
            """
            
            df = pd.read_sql(query, connection, params=[empid, start_date, end_date])
            
            if df.empty:
                return {'dates': [], 'actual': [], 'target': []}
            
            dates = df['date'].dt.strftime('%Y-%m-%d').tolist()
            actual = df['actual_calls'].astype(int).tolist()
            target = [50] * len(dates)  # 50 calls target per day
            
            return {
                'dates': dates,
                'actual': actual,
                'target': target
            }
    except Error as e:
        print(f"Error fetching target data: {e}")
        return {'dates': [], 'actual': [], 'target': []}
    finally:
        if connection and connection.is_connected():
            connection.close()

def get_date_range_calls(empid, start_date, end_date):
    """Get total calls for date range with calculated target"""
    connection = None
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            query = """
            SELECT SUM(total_outbound_calls_connected) as total_calls
            FROM master_table 
            WHERE emp_id = %s AND date BETWEEN %s AND %s
            """
            df = pd.read_sql(query, connection, params=[empid, start_date, end_date])
            
            # Calculate number of days
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
            days = (end_dt - start_dt).days + 1
            
            actual = int(df.iloc[0]['total_calls'] or 0)
            target = 50 * days  # 50 calls per day × number of days
            
            return {'actual': actual, 'target': target, 'days': days, 'start_date': start_date, 'end_date': end_date}
    except:
        return {'actual': 0, 'target': 50, 'days': 1, 'start_date': start_date, 'end_date': end_date}
    finally:
        if connection: connection.close()
        
def get_placement_metrics(df):
    """Calculate placement and confirmation metrics"""
    if df.empty:
        return {
            'last_placement_date': None,
            'last_confirmation_date': None,
            'total_placements': 0,
            'total_confirmations': 0
        }
    
    # Convert closure to numeric and filter > 0
    df['closure_numeric'] = pd.to_numeric(df['closure'], errors='coerce').fillna(0)
    placements_df = df[df['closure_numeric'] > 0]
    confirmations_df = df[df['starts'] > 0]
    
    return {
        'last_placement_date': placements_df['date'].max().strftime('%Y-%m-%d') if not placements_df.empty else None,
        'last_confirmation_date': confirmations_df['date'].max().strftime('%Y-%m-%d') if not confirmations_df.empty else None,
        'total_placements': int(df['closure_numeric'].sum()),
        'total_confirmations': int(df['starts'].sum())
    }

# ROUTES
@app.route('/')
def index():
    """Home page - redirect to login if not authenticated"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        email = request.form.get('email')
        empid = request.form.get('empid')
        
        if not email or not empid:
            flash('Please enter both email and employee ID', 'error')
            return render_template('login.html')
        
        # Authenticate user
        #user = authenticate_user(email, empid)
        user = get_user_with_tenure(email, empid)

        
        if user:
            # Store user info in session
            session['user_id'] = user['emp_id']
            session['user_email'] = user['email_id']
            session['user_name'] = user.get('employee_name', 'Employee')
            session['role'] = user.get('role', 'Employee')
            session['team'] = user.get('team_name', 'N/A')
            session['tenure'] = user.get('tenure', 'N/A')
            session['doj'] = user.get('doj', 'No DOJ') 
            
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or employee ID', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Logout and clear session"""
    session.clear()
    flash('You have been logged out successfully', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    """Main dashboard page"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    

    
    # Get date range from query parameters (default to last 30 days)
    end_date = request.args.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    start_date = request.args.get('start_date', 
                                (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'))
    
    # Get employee data
    empid = session['user_id']
    df = get_employee_data(empid, start_date, end_date)
    
    # Generate basic analytics (for cards and funnel)
    analytics = generate_analytics(df)
    
    # Create simple chart data
    chart_data = create_simple_chart_data(df)
    
    return render_template('dashboard.html', 
                         user_name=session.get('user_name'),
                         empid=empid,
                         analytics=analytics,
                         chart_data=chart_data,
                         start_date=start_date,
                         end_date=end_date)

@app.route('/closures')
def closures_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get date range
    end_date = request.args.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    start_date = request.args.get('start_date', 
                                (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'))
    
    empid = session['user_id']
    df = get_employee_data(empid, start_date, end_date)
    
    # Get placement/confirmation metrics
    placement_metrics = get_placement_metrics(df)
    
    return render_template('closures_dashboard.html', 
                         user_name=session.get('user_name'),
                         empid=empid,
                         start_date=start_date,
                         end_date=end_date,
                         **placement_metrics)

@app.route('/analytics')
def analytics():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    end_date = request.args.get('end_date', datetime.now().strftime('%Y-%m-%d'))
    start_date = request.args.get('start_date', (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d'))
    
    empid = session['user_id']
    metrics = get_analytics_metrics(empid, start_date, end_date)
    
    return render_template('analytics.html', 
                         user_name=session.get('user_name'),
                         empid=empid,
                         start_date=start_date,
                         end_date=end_date,
                         **metrics)

# API ROUTES
@app.route('/api/line-chart-data')
def get_line_chart_data():
    """API endpoint to get line chart data with weekly/daily aggregation support"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    # Get parameters
    view_type = request.args.get('view_type', 'daily')  # daily, weekly, monthly
    period = request.args.get('period')  # e.g., '2024-12' or '2024-12-W3'
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    empid = session['user_id']
    
    # Handle different view types
    if view_type == 'daily' and start_date and end_date:
        # Original daily view (All Time button)
        df = get_employee_data(empid, start_date, end_date)
        line_data = create_line_chart_data(df, start_date, end_date)
        x_values = line_data['dates']
        title_suffix = f"({start_date} to {end_date})"
        
    elif view_type == 'weekly' and period:
        # Weekly view - show daily data for specific week
        df = get_employee_data(empid)
        if df.empty:
            return jsonify({'error': 'No data found'})
        
        # Parse period like '2024-12-W3' 
        year_month, week_str = period.split('-W')
        week_num = int(week_str)
        
        # Filter to specific week
        df['date'] = pd.to_datetime(df['date'])
        df['week_of_month'] = df['date'].apply(lambda x: ((x.day - 1) // 7) + 1)
        week_df = df[(df['date'].dt.strftime('%Y-%m') == year_month) & (df['week_of_month'] == week_num)]
        
        if week_df.empty:
            return jsonify({'error': 'No data for selected week'})
        
        # Group by day of week
        daily_data = week_df.groupby(week_df['date'].dt.strftime('%Y-%m-%d')).agg({
            'submission': 'sum',
            'client_submissions': 'sum'
        }).reset_index()
        
        x_values = daily_data['date'].tolist()
        submissions = daily_data['submission'].tolist()
        client_submissions = daily_data['client_submissions'].tolist()
        title_suffix = f"Week {week_num} of {year_month}"
        
    elif view_type == 'monthly' and period:
        # Monthly view - show weekly aggregated data
        df = get_employee_data(empid)
        if df.empty:
            return jsonify({'error': 'No data found'})
            
        # Filter to selected month
        df['date'] = pd.to_datetime(df['date'])
        month_df = df[df['date'].dt.strftime('%Y-%m') == period]
        
        if month_df.empty:
            return jsonify({'error': 'No data for selected month'})
        
        # Group by week of month
        month_df['week_of_month'] = month_df['date'].apply(lambda x: ((x.day - 1) // 7) + 1)
        weekly_data = month_df.groupby('week_of_month').agg({
            'submission': 'sum',
            'client_submissions': 'sum'
        }).reset_index()
        
        x_values = [f"Week {w}" for w in weekly_data['week_of_month']]
        submissions = weekly_data['submission'].tolist()
        client_submissions = weekly_data['client_submissions'].tolist()
        title_suffix = f"({period})"
    
    else:
        return jsonify({'error': 'Invalid parameters'}), 400
    
    # Create Plotly traces
    traces = [
        {
            'name': 'Submissions',
            'x': x_values,
            'y': submissions,
            'type': 'scatter',
            'mode': 'lines+markers',
            'line': {'color': '#4299e1', 'width': 3},
            'marker': {'color': '#4299e1', 'size': 6},
            'hovertemplate': '<b>%{x}</b><br>Submissions: %{y}<extra></extra>',
        },
        {
            'name': 'Client Submissions', 
            'x': x_values,
            'y': client_submissions,
            'type': 'scatter',
            'mode': 'lines+markers',
            'line': {'color': '#48bb78', 'width': 3},
            'marker': {'color': '#48bb78', 'size': 6},
            'hovertemplate': '<b>%{x}</b><br>Client Submissions: %{y}<extra></extra>',
        }
    ]
    
    # Create layout
    layout = {
        'title': {
            'text': f'Trends {title_suffix}',
            'font': {'size': 14, 'weight': 600, 'family': 'Inter, sans-serif'},
            'x': 0.5,
            'xanchor': 'center'
        },
        'xaxis': {
            'tickfont': {'size': 10},
            'gridcolor': 'rgba(0,0,0,0.1)',
            'gridwidth': 0.5,
            'showgrid': True
        },
        'yaxis': {
            'tickfont': {'size': 10},
            'gridcolor': 'rgba(0,0,0,0.1)',
            'gridwidth': 0.5,
            'showgrid': True,
            'range': [0, max(max(submissions), max(client_submissions)) + 1]
        },
        'legend': {
            'orientation': 'h',
            'y': -0.15,
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 10}
        },
        'hovermode': 'x unified',
        'font': {'size': 11, 'family': 'Inter, sans-serif'},
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)',
        'margin': {'t': 40, 'r': 10, 'b': 15, 'l': 10}
    }
    
    config = {
        'displayModeBar': False,
        'responsive': True,
        'staticPlot': False,
        'scrollZoom': False
    }
    
    return jsonify({
        'traces': traces,
        'layout': layout,
        'config': config
    })


@app.route('/api/heatmap-data')
def get_heatmap_data():
    """API endpoint for client submissions heatmap"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    df = get_employee_data(empid, start_date, end_date)
    
    if df.empty:
        return jsonify({'data': [], 'max_value': 0})
    
    # Format for heatmap
    heatmap_data = []
    for _, row in df.iterrows():
        heatmap_data.append({
            'date': row['date'].strftime('%Y-%m-%d'),
            'value': int(row['client_submissions'])
        })
    
    max_value = int(df['client_submissions'].max())
    
    return jsonify({
        'data': heatmap_data,
        'max_value': max_value
    })

def get_source_wise_data(empid, start_date, end_date):
    """Get source-wise closure and starts data"""
    connection = get_db_connection()
    try:
        # Get closures by source
        closure_query = """
        SELECT `Origin source` as source, COUNT(*) as closures
        FROM closure 
        WHERE `Employee ID` = %s
        """
        closure_params = [str(empid)]
        
        # Get starts by source  
        start_query = """
        SELECT Actual_source as source, COUNT(*) as starts
        FROM starts 
        WHERE Employee_ID = %s
        """
        start_params = [str(empid)]
        
        # Add date filters
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
            start_params.extend([start_date, end_date])
        
        closure_query += " GROUP BY `Origin source` ORDER BY closures DESC"
        start_query += " GROUP BY Actual_source ORDER BY starts DESC"
        
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        # Merge data
        all_sources = set()
        if not closure_df.empty:
            all_sources.update(closure_df['source'].tolist())
        if not start_df.empty:
            all_sources.update(start_df['source'].tolist())
        
        closure_dict = dict(zip(closure_df['source'], closure_df['closures'])) if not closure_df.empty else {}
        start_dict = dict(zip(start_df['source'], start_df['starts'])) if not start_df.empty else {}
        
        # Sort by total volume
        source_data = []
        for source in all_sources:
            if source:
                closures = closure_dict.get(source, 0)
                starts = start_dict.get(source, 0)
                total = closures + starts
                if total > 0:
                    source_data.append((source, closures, starts, total))
        
        source_data.sort(key=lambda x: x[3], reverse=True)
        
        return {
            'sources': [item[0] for item in source_data],
            'closures': [item[1] for item in source_data],
            'starts': [item[2] for item in source_data]
        }
        
    except Exception as e:
        print(f"Source-wise data error: {e}")
        return {'sources': [], 'closures': [], 'starts': []}
    finally:
        if connection:
            connection.close()


@app.route('/api/source-wise-data')
def get_source_wise_data_api():
    """API endpoint for source-wise closure vs starts horizontal bar chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_source_wise_data(empid, start_date, end_date)
    
    if not data['sources']:
        return jsonify({'error': 'No source data found'})
    
    # Create horizontal bar traces
    traces = [
        {
            'name': 'Closures',
            'y': data['sources'],
            'x': data['closures'],
            'type': 'bar',
            'orientation': 'h',
            'marker': {'color': '#2c3e50'},
            'hovertemplate': '<b>%{y}</b><br>Closures: %{x}<extra></extra>'
        },
        {
            'name': 'Starts',
            'y': data['sources'],
            'x': data['starts'],
            'type': 'bar',
            'orientation': 'h',
            'marker': {'color': '#3498db'},
            'hovertemplate': '<b>%{y}</b><br>Starts: %{x}<extra></extra>'
        }
    ]
    
    max_val = max(max(data['closures']), max(data['starts']))
    
    layout = {
        'title': {
            'font': {'size': 16, 'family': 'Inter, sans-serif'},
            'x': 0.5,
            'xanchor': 'center'
        },
        'height': 400,
        'margin': {'t': 30, 'r': 30, 'b': 200, 'l': 150},
        'barmode': 'group',
        'bargap': 0.4,
        'bargroupgap': 0.15,
        'xaxis': {
            
            'range': [0, max_val + 5],
            'autorange': False
        },
        'yaxis': {
            
            'tickfont': {'size': 10},
            'type': 'category'
        },
        'legend': {
            'orientation': 'h',
            'y': -0.1,
            'x': 0.5,
            'xanchor': 'center'
        },
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)'
    }
    
    config = {'displayModeBar': False, 'responsive': True}
    
    return jsonify({'traces': traces, 'layout': layout, 'config': config})


@app.route('/api/chart-periods')
def get_chart_periods():
    """API endpoint to get available periods for chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    view_type = request.args.get('view_type', 'yearly')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # Get employee data
    empid = session['user_id']
    df = get_employee_data(empid, start_date, end_date)
    
    # Create simple chart data
    chart_data = create_simple_chart_data(df)
    
    periods = []
    if view_type == 'yearly':
        periods = [
            {'value': year['year'], 'label': f"Year {year['year']}"} 
            for year in chart_data['yearly_data']
        ]
    elif view_type == 'monthly':
        periods = [
            {'value': month['month'], 'label': month['month']} 
            for month in chart_data['monthly_data']
        ]
    elif view_type == 'weekly':
        periods = [
            {'value': week['week_start'], 'label': week['week_label']} 
            for week in chart_data['weekly_data']
        ]
    
    print(f"API: Found {len(periods)} periods for {view_type} view")
    
    return jsonify({'periods': periods})

@app.route('/api/chart-config')
def get_chart_config():
    """API endpoint to get compact chart configuration - Power BI Style"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    view_type = request.args.get('view_type', 'yearly')
    selected_period = request.args.get('period')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # Get employee data
    empid = session['user_id']
    df = get_employee_data(empid, start_date, end_date)
    
    # Create chart data
    chart_data = create_simple_chart_data(df)
    
    # Common compact layout configuration for Power BI style
    compact_layout = {
        'height': 280, 
        'margin': {'t': 20, 'r': 10, 'b': 0, 'l': 10},
        'barmode': 'group',
        'bargap': 0.4,  # Space between groups
        'bargroupgap': 0.15,  # Space between bars in group
        'font': {'size': 11, 'family': 'Inter, sans-serif'},
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)',
        'showlegend': True,
        'legend': {
            'orientation': 'h',
            'y': -0.15,
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 10}
        },
        'xaxis': {
            'title': {'font': {'size': 11}},
            'tickfont': {'size': 10},
            'gridcolor': 'rgba(0,0,0,0.1)',
            'gridwidth': 0.5,
            'showgrid': True
        },
        'yaxis': {
            'tickfont': {'size': 10},
            'gridcolor': 'rgba(0,0,0,0.1)',
            'gridwidth': 0.5,
            'showgrid': True
        }
    }
    
    # Compact Power BI style colors
    colors = {
        'submissions': '#1f77b4',      # Professional blue
        'client_submissions': '#2ca02c',  # Professional green
        'interviews': '#ff7f0e'           # Professional orange
    }
    
    if view_type == 'yearly':
        # Find selected year data
        year_data = None
        for year in chart_data['yearly_data']:
            if year['year'] == selected_period:
                year_data = year
                break
        
        if not year_data:
            return jsonify({'error': 'No data for selected year'})
        
        # Create compact chart configuration for YEARLY view
        months = [month['month'] for month in year_data['months']]
        submissions = [month['submissions'] for month in year_data['months']]
        client_submissions = [month['client_submissions'] for month in year_data['months']]
        interviews = [month['interviews'] for month in year_data['months']]
        
        traces = [
            {
                'name': 'Submissions',
                'x': months,
                'y': submissions,
                'type': 'bar',
                'marker': {
                    'color': colors['submissions'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Submissions: %{y}<extra></extra>'
            },
            {
                'name': 'Client Submissions',
                'x': months,
                'y': client_submissions,
                'type': 'bar',
                'marker': {
                    'color': colors['client_submissions'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Client Submissions: %{y}<extra></extra>'
            },
            {
                'name': 'Interviews',
                'x': months,
                'y': interviews,
                'type': 'bar',
                'marker': {
                    'color': colors['interviews'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Interviews: %{y}<extra></extra>'
            }
        ]
        
        layout = compact_layout.copy()
        layout.update({
            'title': {
                'text': f'{selected_period} - Monthly Performance',
                'font': {'size': 14, 'weight': 600},
                'x': 0.5,
                'xanchor': 'center'
            },
            'xaxis': {
                **compact_layout['xaxis'],
            }
        })
        
    elif view_type == 'monthly':
        # Find selected month data
        month_data = None
        for month in chart_data['monthly_data']:
            if month['month'] == selected_period:
                month_data = month
                break
        
        if not month_data:
            return jsonify({'error': 'No data for selected month'})
        
        # Create compact chart configuration for MONTHLY view
        weeks = [week['week'] for week in month_data['weeks']]
        submissions = [week['submissions'] for week in month_data['weeks']]
        client_submissions = [week['client_submissions'] for week in month_data['weeks']]
        interviews = [week['interviews'] for week in month_data['weeks']]
        
        traces = [
            {
                'name': 'Submissions',
                'x': weeks,
                'y': submissions,
                'type': 'bar',
                'marker': {
                    'color': colors['submissions'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Submissions: %{y}<extra></extra>'
            },
            {
                'name': 'Client Submissions',
                'x': weeks,
                'y': client_submissions,
                'type': 'bar',
                'marker': {
                    'color': colors['client_submissions'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Client Submissions: %{y}<extra></extra>'
            },
            {
                'name': 'Interviews',
                'x': weeks,
                'y': interviews,
                'type': 'bar',
                'marker': {
                    'color': colors['interviews'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Interviews: %{y}<extra></extra>'
            }
        ]
        
        layout = compact_layout.copy()
        layout.update({
            'title': {
                'text': f'{selected_period} - Weekly Breakdown',
                'font': {'size': 14, 'weight': 600},
                'x': 0.5,
                'xanchor': 'center'
            },
            'xaxis': {
                **compact_layout['xaxis'],
                'title': {'text': 'Weeks', 'font': {'size': 11}}
            }
        })
        
    elif view_type == 'weekly':
        # Find selected week data
        week_data = None
        for week in chart_data['weekly_data']:
            if week['week_start'] == selected_period:
                week_data = week
                break
        
        if not week_data:
            return jsonify({'error': 'No data for selected week'})
        
        # Create compact chart configuration for WEEKLY view
        day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        days_dict = {day['day']: day for day in week_data['days']}
        
        days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']  # Shortened day names
        submissions = [days_dict.get(day_order[i], {'submissions': 0})['submissions'] for i in range(7)]
        client_submissions = [days_dict.get(day_order[i], {'client_submissions': 0})['client_submissions'] for i in range(7)]
        interviews = [days_dict.get(day_order[i], {'interviews': 0})['interviews'] for i in range(7)]
        
        traces = [
            {
                'name': 'Submissions',
                'x': days,
                'y': submissions,
                'type': 'bar',
                'marker': {
                    'color': colors['submissions'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Submissions: %{y}<extra></extra>'
            },
            {
                'name': 'Client Submissions',
                'x': days,
                'y': client_submissions,
                'type': 'bar',
                'marker': {
                    'color': colors['client_submissions'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Client Submissions: %{y}<extra></extra>'
            },
            {
                'name': 'Interviews',
                'x': days,
                'y': interviews,
                'type': 'bar',
                'marker': {
                    'color': colors['interviews'],
                    'line': {'width': 0}
                },
                'hovertemplate': '<b>%{x}</b><br>Interviews: %{y}<extra></extra>'
            }
        ]
        
        layout = compact_layout.copy()
        layout.update({
            'title': {
                'text': f'{week_data["week_label"]} - Daily Performance',
                'font': {'size': 14, 'weight': 600},
                'x': 0.5,
                'xanchor': 'center'
            },
            'xaxis': {
                **compact_layout['xaxis'],
                'title': {'text': 'Days', 'font': {'size': 11}}
            }
        })
    
    # Compact configuration
    config = {
        'displayModeBar': False,
        'responsive': True,
        'staticPlot': False,
        'scrollZoom': False
    }
    
    return jsonify({
        'traces': traces,
        'layout': layout,
        'config': config
    })

@app.route('/api/zero-alerts')
def get_zero_alerts():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    df = get_employee_data(empid, start_date, end_date)
    
    if df.empty:
        return jsonify({'zero_days': 0, 'consecutive_streak': 0, 'show_alert': False, 'total_present_days': 0})
    
    # Filter only Present days
    present_days = df[df['attendance_type1'] == 'P'].sort_values('date')
    
    if present_days.empty:
        return jsonify({'zero_days': 0, 'consecutive_streak': 0, 'show_alert': False, 'total_present_days': 0})
    
    # Count zero days among present days
    zero_days = len(present_days[present_days['client_submissions'] == 0])
    
    # Check current streak from most recent days
    current_streak = 0
    for _, row in present_days.iloc[::-1].iterrows():  # Most recent first
        if row['client_submissions'] == 0:
            current_streak += 1
        else:
            break  # Streak broken by submissions > 0
    
    # Only alert if currently in active streak ≥ 5
    show_alert = current_streak >= 5
    
    return jsonify({
        'zero_days': zero_days,
        'consecutive_streak': current_streak,
        'show_alert': show_alert,
        'total_present_days': len(present_days)
    })

@app.route('/api/calls-pie-data')
def get_calls_pie_chart():
    """API endpoint for outbound calls pie chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    pie_data = get_calls_pie_data(empid, start_date, end_date)
    
    if not pie_data['values']:
        return jsonify({'error': 'No call data found'})
    
    trace = {
        'type': 'pie',
        'labels': pie_data['labels'],
        'values': pie_data['values'],
        'marker': {
            'colors': ['#E74C3C', '#2ECC71'],
            'line': {'color': '#ffffff', 'width': 3}
        },
        'hole': 0.6,  # Larger hole to avoid text overlap
        'hovertemplate': '<b>%{label}</b><br>%{value} calls (%{percent})<extra></extra>',
        'textinfo': 'none',
        'showlegend': True,
        'legendgroup': 'calls'
    }
    
    # Convert seconds to minutes
    avg_minutes = round(pie_data['avg_duration'] / 60, 1)
    
    layout = {
    'annotations': [
        {
            'text': f'<b style="font-size:20px">{pie_data["total"]}</b><br><span style="color:#666;font-size:11px">Total Calls</span><br><span style="color:#999;font-size:10px">{pie_data["daily_avg"]}/day avg</span>',
            'x': 0.5, 'y': 0.5,
            'font': {'family': 'Inter'},
            'showarrow': False
        }
    ],
    'showlegend': False,
    'height': 180,
    'margin': {'t': 10, 'r': 10, 'b': 10, 'l': 10}
}
    
    config = {
        'displayModeBar': False,
        'responsive': True
    }
    
    return jsonify({
        'traces': [trace],
        'layout': layout,
        'config': config
    })

@app.route('/api/target-vs-actual')
def get_target_vs_actual_chart():
    """API endpoint for target vs actual calls chart - Daily view"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_target_vs_actual_data(empid, start_date, end_date)
    
    if not data['dates']:
        return jsonify({'error': 'No data found'})
    
    traces = [
        {
            'name': 'Actual Calls',
            'x': data['dates'],
            'y': data['actual'],
            'type': 'bar',
            'marker': {'color': '#3498db'},
            'hovertemplate': '<b>%{x}</b><br>Actual: %{y} calls<extra></extra>'
        },
        {
            'name': 'Target (50)',
            'x': data['dates'],
            'y': data['target'],
            'type': 'scatter',
            'mode': 'lines',
            'line': {'color': '#e74c3c', 'width': 3, 'dash': 'dash'},
            'hovertemplate': '<b>%{x}</b><br>Target: %{y} calls<extra></extra>'
        }
    ]
    
    layout = {
        'title': {'text': 'Daily Target vs Actual Calls', 'font': {'size': 16}},
        'height': 280,
        'margin': {'t': 50, 'b': 30, 'l': 30, 'r': 30},
        'font': {'size': 12},
        'xaxis': {'title': 'Date'},
        'yaxis': {'title': 'Calls Count'},
        'legend': {'orientation': 'h', 'y': -0.15, 'x': 0.5, 'xanchor': 'center'}
    }
    
    return jsonify({'traces': traces, 'layout': layout, 'config': {'displayModeBar': False}})


@app.route('/api/gauge-data')
def get_gauge_data():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    empid = session['user_id']
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    data = get_date_range_calls(empid, start_date, end_date)
    
    # Update gauge range to accommodate larger targets
    gauge_max = max(data['target'] + 50, 100)
    
    trace = {
        'type': 'indicator',
        'mode': 'gauge+number',
        'value': data['actual'],
        'domain': {'x': [0, 1], 'y': [0, 1]},
        'gauge': {
            'axis': {'range': [None, gauge_max]},
            'bar': {'color': '#3498db'},
            'steps': [
                {'range': [0, data['target']*0.5], 'color': '#ffebee'},
                {'range': [data['target']*0.5, data['target']*0.8], 'color': '#fff3e0'},
                {'range': [data['target']*0.8, data['target']], 'color': '#e8f5e8'}
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': data['target']
            }
        }
    }
    
    layout = {
        'title': {
            'text': f"{data['start_date']} to {data['end_date']}<br>{data['actual']}/{data['target']} calls ({data['days']} days)",
            'x': 0.5,
            'font': {'size': 12}
        },
        'height': 280,
        'margin': {'t': 60, 'b': 30, 'l': 30, 'r': 30},
        'font': {'size': 12},
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)'
    }
    
    return jsonify({'traces': [trace], 'layout': layout, 'config': {'displayModeBar': False}})
@app.route('/api/data')
def api_data():
    """API endpoint to get employee data as JSON"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    df = get_employee_data(empid, start_date, end_date)
    
    # Convert DataFrame to JSON safely
    data_dict = df.to_dict('records') if not df.empty else []
    
    return jsonify({
        'data': data_dict,
        'total_records': len(df)
    })

@app.route('/api/table-data')
def get_table_data():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Not authenticated'}), 401
        
        table_type = request.args.get('table', 'closure')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        page = int(request.args.get('page', 1))
        per_page = 20
        
        empid = str(session['user_id'])
        connection = get_db_connection()
        
        # Build queries
        if table_type == 'closure':
            base_query = "SELECT * FROM closure WHERE `Employee ID` = %s"
            count_query = "SELECT COUNT(*) as count FROM closure WHERE `Employee ID` = %s"
            date_filter = " AND Date BETWEEN %s AND %s"
            order_clause = " ORDER BY Date DESC"
        else:
            base_query = "SELECT * FROM starts WHERE Employee_ID = %s"
            count_query = "SELECT COUNT(*) as count FROM starts WHERE Employee_ID = %s"
            date_filter = " AND Start_Date BETWEEN %s AND %s"
            order_clause = " ORDER BY Start_Date DESC"
        
        params = [empid]
        if start_date and end_date:
            base_query += date_filter
            count_query += date_filter
            params.extend([start_date, end_date])
        
        # Get total count
        count_df = pd.read_sql(count_query, connection, params=params)
        total_records = int(count_df.iloc[0]['count'])
        
        # Get paginated data
        offset = (page - 1) * per_page
        data_query = base_query + order_clause + f" LIMIT {per_page} OFFSET {offset}"
        
        df = pd.read_sql(data_query, connection, params=params)
        
        # Convert data to JSON-serializable format
        rows = []
        for _, row in df.iterrows():
            rows.append([str(val) if val is not None else '' for val in row.values])

        print(f"Query: {data_query}")
        print(f"Params: {params}")
        print(f"DataFrame shape: {df.shape}")
        print(f"First few rows: {df.head()}")
        
        return jsonify({
            'columns': df.columns.tolist(),
            'rows': rows,
            'total_records': total_records,
            'total_pages': max(1, (total_records + per_page - 1) // per_page),
            'current_page': page,
            'start_record': offset + 1,
            'end_record': min(offset + per_page, total_records)
        })
        
    except Exception as e:
        print(f"API Error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/export-data', methods=['POST'])
def export_data():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Not authenticated'}), 401
        
        data = request.get_json()
        table_type = data['table']
        columns = data['columns']
        format_type = data['format']
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        empid = str(session['user_id'])
        connection = get_db_connection()
        
        # Build query
        if table_type == 'closure':
            query = "SELECT * FROM closure WHERE `Employee ID` = %s"
            date_filter = " AND Date BETWEEN %s AND %s"
        else:
            query = "SELECT * FROM starts WHERE Employee_ID = %s"
            date_filter = " AND Start_Date BETWEEN %s AND %s"
        
        params = [empid]
        if start_date and end_date:
            query += date_filter
            params.extend([start_date, end_date])
        
        # Get data
        df = pd.read_sql(query, connection, params=params)
        
        # Filter columns
        df_filtered = df[columns]
        
        # Create response
        if format_type == 'csv':
            output = df_filtered.to_csv(index=False)
            response = make_response(output)
            response.headers['Content-Type'] = 'text/csv'
            response.headers['Content-Disposition'] = f'attachment; filename={table_type}_export.csv'
        else:  # excel
            from io import BytesIO
            output = BytesIO()
            # FIX: Use xlsxwriter engine explicitly
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                df_filtered.to_excel(writer, index=False, sheet_name='Data')
            
            output.seek(0)
            response = make_response(output.getvalue())
            response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            response.headers['Content-Disposition'] = f'attachment; filename={table_type}_export.xlsx'
        
        return response
        
    except Exception as e:
        print(f"Export error: {str(e)}")
        return jsonify({'error': str(e)}), 500
    finally:
        if connection:
            connection.close()

@app.route('/test-db')
def test_db():
    """Test database connection"""
    connection = None
    try:
        connection = get_db_connection()
        if connection and connection.is_connected():
            cursor = connection.cursor()
            cursor.execute("SELECT COUNT(*) as count FROM master_table LIMIT 1")
            result = cursor.fetchone()
            cursor.close()
            return jsonify({
                'status': 'success',
                'message': 'Database connected successfully',
                'total_records': result[0] if result else 0
            })
        else:
            return jsonify({
                'status': 'error',
                'message': 'Could not connect to database'
            })
    except Error as e:
        return jsonify({
            'status': 'error',
            'message': f'Database error: {str(e)}'
        })
    finally:
        if connection and connection.is_connected():
            connection.close()

# ANALYTICS API ROUTES
@app.route('/api/analytics-metrics')
def get_analytics_metrics_api():
    """API endpoint for analytics metrics"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    metrics = get_analytics_metrics(empid, start_date, end_date)
    return jsonify(metrics)

@app.route('/api/analytics-trend')
def get_analytics_trend_api():
    """API endpoint for analytics trend chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    trend_data = get_analytics_trend_data(empid, start_date, end_date)
    return jsonify(trend_data)

@app.route('/api/analytics-conversion')
def get_analytics_conversion():
    """API endpoint for conversion funnel in analytics"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    # Get main data for submissions/interviews
    main_df = get_employee_data(empid, start_date, end_date)
    
    # Get closure and starts counts
    connection = get_db_connection()
    try:
        closure_query = "SELECT COUNT(*) as count FROM closure WHERE `Employee ID` = %s"
        start_query = "SELECT COUNT(*) as count FROM starts WHERE Employee_ID = %s"
        
        closure_params = [empid]
        start_params = [empid]
        
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
            start_params.extend([start_date, end_date])
        
        closure_count = pd.read_sql(closure_query, connection, params=closure_params)
        start_count = pd.read_sql(start_query, connection, params=start_params)
        
        # Calculate funnel data
        submissions = int(main_df['submission'].sum()) if not main_df.empty else 0
        client_submissions = int(main_df['client_submissions'].sum()) if not main_df.empty else 0
        interviews = int(main_df['interviewer_schedules'].sum()) if not main_df.empty else 0
        closures = int(closure_count.iloc[0]['count'])
        starts = int(start_count.iloc[0]['count'])
        
        funnel_data = [
            {'stage': 'Submissions', 'count': submissions, 'percentage': 100},
            {'stage': 'Client Submissions', 'count': client_submissions, 'percentage': (client_submissions/submissions*100) if submissions > 0 else 0},
            {'stage': 'Interviews', 'count': interviews, 'percentage': (interviews/submissions*100) if submissions > 0 else 0},
            {'stage': 'Closures', 'count': closures, 'percentage': (closures/submissions*100) if submissions > 0 else 0},
            {'stage': 'Starts', 'count': starts, 'percentage': (starts/submissions*100) if submissions > 0 else 0}
        ]
        
        return jsonify({'funnel_data': funnel_data})
        
    except Exception as e:
        print(f"Conversion funnel error: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        if connection:
            connection.close()

@app.route('/api/analytics-timeline')
def get_analytics_timeline():
    """API endpoint for recent activity timeline"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    connection = get_db_connection()
    
    try:
        activities = []
        
        # Get recent closures
        closure_query = """
        SELECT Date, 'closure' as type, 
               CONCAT('Client: ', COALESCE(`Client Name`, 'N/A'), 
                      ' | Position: ', COALESCE(`Position`, 'N/A')) as details
        FROM closure 
        WHERE `Employee ID` = %s
        """
        closure_params = [empid]
        
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
        
        closure_query += " ORDER BY Date DESC LIMIT 10"
        
        # Get recent starts
        start_query = """
        SELECT Start_Date as Date, 'start' as type, 
               CONCAT('Position: ', COALESCE(`Position`, 'N/A'),
                      ' | Client: ', COALESCE(`Client`, 'N/A')) as details
        FROM starts 
        WHERE Employee_ID = %s
        """
        start_params = [empid]
        
        if start_date and end_date:
            start_query += " AND Start_Date BETWEEN %s AND %s"
            start_params.extend([start_date, end_date])
        
        start_query += " ORDER BY Start_Date DESC LIMIT 10"
        
        # Execute queries
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        # Combine and sort activities
        all_activities = []
        
        for _, row in closure_df.iterrows():
            all_activities.append({
                'date': row['Date'].strftime('%Y-%m-%d'),
                'type': 'closure',
                'details': row['details']
            })
        
        for _, row in start_df.iterrows():
            all_activities.append({
                'date': row['Date'].strftime('%Y-%m-%d'),
                'type': 'start',
                'details': row['details']
            })
        
        # Sort by date descending and limit to 15 most recent
        all_activities.sort(key=lambda x: x['date'], reverse=True)
        activities = all_activities[:15]
        
        return jsonify({'activities': activities})
        
    except Exception as e:
        print(f"Timeline error: {e}")
        return jsonify({'activities': []})
    finally:
        if connection:
            connection.close()


    

def get_margin_analysis(empid, start_date, end_date):
    """Get margin analysis metrics"""
    connection = get_db_connection()
    try:
        query = """
        SELECT 
    MAX(CAST(REPLACE(Margin, '$', '') AS DECIMAL(10,2))) as highest_margin,
    MIN(CAST(REPLACE(Margin, '$', '') AS DECIMAL(10,2))) as lowest_margin,
    AVG(CAST(REPLACE(Margin, '$', '') AS DECIMAL(10,2))) as average_margin,
    COUNT(*) as total_deals
FROM closure 
WHERE TRIM(`Employee ID`) = %s 
AND Margin IS NOT NULL AND Margin != ''
        """
        params = [str(empid)]
        
        if start_date and end_date:
            query += " AND Date BETWEEN %s AND %s"
            params.extend([start_date, end_date])
        
        df = pd.read_sql(query, connection, params=params)
        
        if df.empty or df.iloc[0]['total_deals'] == 0:
            return {
                'highest_margin': 0,
                'lowest_margin': 0,
                'average_margin': 0,
                'total_deals': 0
            }
        
        row = df.iloc[0]
        return {
            'highest_margin': round(float(row['highest_margin'] or 0), 2),
            'lowest_margin': round(float(row['lowest_margin'] or 0), 2),
            'average_margin': round(float(row['average_margin'] or 0), 2),
            'total_deals': int(row['total_deals'])
        }
        
    except Exception as e:
        print(f"Margin analysis error: {e}")
        return {'highest_margin': 0, 'lowest_margin': 0, 'average_margin': 0, 'total_deals': 0}
    finally:
        if connection: connection.close()

def get_closure_starts_trend(empid, start_date, end_date):
    """Get monthly closure vs starts trend"""
    connection = get_db_connection()
    try:
        # Closures by month
        closure_query = """
        SELECT DATE_FORMAT(Date, '%Y-%m') as month, COUNT(*) as closures
        FROM closure WHERE `Employee ID` = %s
        """
        closure_params = [str(empid)]
        
        # Starts by month  
        start_query = """
        SELECT DATE_FORMAT(Start_Date, '%Y-%m') as month, COUNT(*) as starts
        FROM starts WHERE Employee_ID = %s
        """
        start_params = [str(empid)]
        
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
            start_params.extend([start_date, end_date])
        
        closure_query += " GROUP BY DATE_FORMAT(Date, '%Y-%m') ORDER BY month"
        start_query += " GROUP BY DATE_FORMAT(Start_Date, '%Y-%m') ORDER BY month"
        
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        # Merge and create complete date range
        all_months = set()
        if not closure_df.empty: all_months.update(closure_df['month'].tolist())
        if not start_df.empty: all_months.update(start_df['month'].tolist())
        
        if not all_months:
            return {'months': [], 'closures': [], 'starts': []}
        
        months = sorted(list(all_months))
        closure_dict = dict(zip(closure_df['month'], closure_df['closures'])) if not closure_df.empty else {}
        start_dict = dict(zip(start_df['month'], start_df['starts'])) if not start_df.empty else {}
        
        return {
            'months': months,
            'closures': [closure_dict.get(month, 0) for month in months],
            'starts': [start_dict.get(month, 0) for month in months]
        }
        
    except Exception as e:
        print(f"Trend analysis error: {e}")
        return {'months': [], 'closures': [], 'starts': []}
    finally:
        if connection: connection.close()

def get_client_analysis(empid, start_date, end_date):
    """Get client-wise analysis"""
    connection = get_db_connection()
    try:
        # Client-wise closures
        closure_query = """
        SELECT Client as client, COUNT(*) as closures, 
               AVG(Margin) as avg_margin
        FROM closure WHERE `Employee ID` = %s
        """
        closure_params = [str(empid)]
        
        # Client-wise starts
        start_query = """
        SELECT Client as client, COUNT(*) as starts
        FROM starts WHERE Employee_ID = %s
        """
        start_params = [str(empid)]
        
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
            start_params.extend([start_date, end_date])
        
        closure_query += " GROUP BY Client ORDER BY closures DESC LIMIT 10"
        start_query += " GROUP BY Client ORDER BY starts DESC LIMIT 10"
        
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        # Format data
        client_closures = []
        if not closure_df.empty:
            for _, row in closure_df.iterrows():
                client_closures.append({
                    'client': row['client'] or 'Unknown',
                    'closures': int(row['closures']),
                    'avg_margin': round(float(row['avg_margin'] or 0), 2)
                })
        
        client_starts = []
        if not start_df.empty:
            for _, row in start_df.iterrows():
                client_starts.append({
                    'client': row['client'] or 'Unknown',
                    'starts': int(row['starts'])
                })
        
        return {
            'top_clients_closures': client_closures,
            'top_clients_starts': client_starts
        }
        
    except Exception as e:
        print(f"Client analysis error: {e}")
        return {'top_clients_closures': [], 'top_clients_starts': []}
    finally:
        if connection: connection.close()

# API Routes
@app.route('/api/margin-analysis')
def get_margin_analysis_api():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_margin_analysis(empid, start_date, end_date)
    return jsonify(data)

@app.route('/api/closure-starts-trend')
def get_closure_starts_trend_api():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_closure_starts_trend(empid, start_date, end_date)
    return jsonify(data)

@app.route('/api/client-analysis')
def get_client_analysis_api():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_client_analysis(empid, start_date, end_date)
    return jsonify(data)

    

@app.route('/api/debug-closure-data')
def debug_closure_data():
    """Debug route to check actual closure data"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    empid = session['user_id']
    connection = get_db_connection()
    
    try:
        # Check exact data in closure table
        debug_query = """
        SELECT 
            `Employee ID`,
            Date,
            COUNT(*) as record_count
        FROM closure 
        WHERE `Employee ID` = %s
        GROUP BY `Employee ID`, Date
        ORDER BY Date
        """
        
        df = pd.read_sql(debug_query, connection, params=[str(empid)])
        
        # Also check total count
        total_query = "SELECT COUNT(*) as total FROM closure WHERE `Employee ID` = %s"
        total_df = pd.read_sql(total_query, connection, params=[str(empid)])
        
        return jsonify({
            'employee_id': str(empid),
            'total_records': int(total_df.iloc[0]['total']),
            'grouped_by_date': df.to_dict('records'),
            'query_used': debug_query
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection:
            connection.close()


@app.route('/api/enhanced-metrics')
def get_enhanced_metrics():
    """Enhanced metrics API with proper closure/starts filtering"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = str(session['user_id'])
    
    connection = get_db_connection()
    
    try:
        # Get last closure date where closure > 0
        last_closure_query = """
        SELECT MAX(Date) as last_date 
        FROM closure 
        WHERE TRIM(`Employee ID`) = %s
        """
        closure_params = [empid]
        
        if start_date and end_date:
            last_closure_query += " AND Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
        
        # Get last start date where starts > 0  
        last_start_query = """
        SELECT MAX(Start_Date) as last_date
        FROM starts 
        WHERE TRIM(Employee_ID) = %s
        """
        start_params = [empid]
        
        if start_date and end_date:
            last_start_query += " AND Start_Date BETWEEN %s AND %s"
            start_params.extend([start_date, end_date])
        
        # Get total counts
        total_closure_query = """
        SELECT COUNT(*) as count 
        FROM closure 
        WHERE TRIM(`Employee ID`) = %s
        """
        total_start_query = """
        SELECT COUNT(*) as count 
        FROM starts 
        WHERE TRIM(Employee_ID) = %s
        """
        
        total_closure_params = [empid]
        total_start_params = [empid]
        
        if start_date and end_date:
            total_closure_query += " AND Date BETWEEN %s AND %s"
            total_start_query += " AND Start_Date BETWEEN %s AND %s"
            total_closure_params.extend([start_date, end_date])
            total_start_params.extend([start_date, end_date])
        
        # Execute queries
        last_closure = pd.read_sql(last_closure_query, connection, params=closure_params)
        last_start = pd.read_sql(last_start_query, connection, params=start_params)
        total_closures = pd.read_sql(total_closure_query, connection, params=total_closure_params)
        total_starts = pd.read_sql(total_start_query, connection, params=total_start_params)
        
        return jsonify({
            'last_closure_date': last_closure.iloc[0]['last_date'].strftime('%Y-%m-%d') if pd.notna(last_closure.iloc[0]['last_date']) else 'No data',
            'last_start_date': last_start.iloc[0]['last_date'].strftime('%Y-%m-%d') if pd.notna(last_start.iloc[0]['last_date']) else 'No data',
            'total_closures': int(total_closures.iloc[0]['count']),
            'total_starts': int(total_starts.iloc[0]['count'])
        })
        
    except Exception as e:
        print(f"Enhanced metrics error: {e}")
        return jsonify({
            'last_closure_date': 'Error',
            'last_start_date': 'Error',
            'total_closures': 0,
            'total_starts': 0
        })
    finally:
        if connection:
            connection.close()

@app.route('/api/margin-trend')
def get_margin_trend():
    """Get monthly margin trend data"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = str(session['user_id'])
    
    connection = get_db_connection()
    try:
        query = """
        SELECT 
            DATE_FORMAT(Date, '%Y-%m') as month,
            MAX(CAST(REPLACE(Margin, '$', '') AS DECIMAL(10,2))) as highest_margin,
            MIN(CAST(REPLACE(Margin, '$', '') AS DECIMAL(10,2))) as lowest_margin,
            AVG(CAST(REPLACE(Margin, '$', '') AS DECIMAL(10,2))) as average_margin
        FROM closure 
        WHERE TRIM(`Employee ID`) = %s AND Margin IS NOT NULL AND Margin != ''
        """
        params = [empid]
        
        if start_date and end_date:
            query += " AND Date BETWEEN %s AND %s"
            params.extend([start_date, end_date])
        
        query += " GROUP BY DATE_FORMAT(Date, '%Y-%m') ORDER BY month"
        
        df = pd.read_sql(query, connection, params=params)
        
        if df.empty:
            return jsonify({'months': [], 'highest': [], 'lowest': [], 'average': []})
        
        return jsonify({
            'months': df['month'].tolist(),
            'highest': [round(float(x), 0) for x in df['highest_margin']],
            'lowest': [round(float(x), 0) for x in df['lowest_margin']], 
            'average': [round(float(x), 0) for x in df['average_margin']]
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection: connection.close()

def get_client_wise_data(empid, start_date, end_date):
   """Get client-wise closure and starts data"""
   connection = get_db_connection()
   try:
       # Get closures by client
       closure_query = """
       SELECT Client, COUNT(*) as closures
       FROM closure 
       WHERE `Employee ID` = %s
       """
       closure_params = [str(empid)]
       
       # Get starts by client  
       start_query = """
       SELECT Client, COUNT(*) as starts
       FROM starts 
       WHERE Employee_ID = %s
       """
       start_params = [str(empid)]
       
       # Add date filters
       if start_date and end_date:
           closure_query += " AND Date BETWEEN %s AND %s"
           start_query += " AND Start_Date BETWEEN %s AND %s"
           closure_params.extend([start_date, end_date])
           start_params.extend([start_date, end_date])
       
       closure_query += " GROUP BY Client ORDER BY closures DESC"
       start_query += " GROUP BY Client ORDER BY starts DESC"
       
       closure_df = pd.read_sql(closure_query, connection, params=closure_params)
       start_df = pd.read_sql(start_query, connection, params=start_params)

       print(f"DEBUG - Closure DF: {closure_df.to_dict('records')}")
       print(f"DEBUG - Start DF: {start_df.to_dict('records')}")
       
       # Merge data
       all_clients = set()
       if not closure_df.empty:
           all_clients.update(closure_df['Client'].tolist())
       if not start_df.empty:
           all_clients.update(start_df['Client'].tolist())
       
       closure_dict = dict(zip(closure_df['Client'], closure_df['closures'])) if not closure_df.empty else {}
       start_dict = dict(zip(start_df['Client'], start_df['starts'])) if not start_df.empty else {}
       
       # Sort by total volume
       client_data = []
       for client in all_clients:
           client_name = client if client else 'Unknown Client'
           closures = closure_dict.get(client, 0)
           starts = start_dict.get(client, 0)
           total = closures + starts
           if total > 0:  # Only include clients with data
               client_data.append((client_name, closures, starts, total))
       
       client_data.sort(key=lambda x: x[3], reverse=True)  # Sort by total
       
       data = {
           'clients': [item[0] for item in client_data],
           'closures': [item[1] for item in client_data],
           'starts': [item[2] for item in client_data]
       }
       
       print(f"DEBUG - Final result: clients={data['clients']}, closures={data['closures']}, starts={data['starts']}")
       
       return data
       
   except Exception as e:
       print(f"Client-wise data error: {e}")
       return {'clients': [], 'closures': [], 'starts': []}
   finally:
       if connection:
           connection.close()

def get_user_with_tenure(email, empid):
    print(f"DEBUG - get_user_with_tenure called with {email}, {empid}")
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)
        
        query = """
        SELECT m.emp_id, m.employee_name, m.email_id, m.role, m.team_name, e.doj
        FROM master_table m
        LEFT JOIN employee_data e ON m.emp_id = e.emp_id
        WHERE m.email_id = %s AND m.emp_id = %s LIMIT 1
        """
        cursor.execute(query, (email, empid))
        user = cursor.fetchone()
        print(f"DEBUG - get_user_with_tenure result: {user}")
        
        if user and user.get('doj'):
            from datetime import datetime
            doj = user['doj']
            print(f"DEBUG - DOJ found: {doj}")
            today = datetime.now().date()
            tenure_days = (today - doj).days
            years = tenure_days // 365
            months = (tenure_days % 365) // 30
            
            user['tenure'] = f"{years}y {months}m"
            user['doj'] = str(doj)
            print(f"DEBUG - Final tenure: {user['tenure']}")
        else:
            if user:
                user['tenure'] = 'N/A'
                user['doj'] = 'No DOJ'
                print("DEBUG - No DOJ found")
        
        return user
    except Exception as e:
        print(f"get_user_with_tenure error: {e}")
        return None
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/client-wise-data')
def get_client_wise_data_api():
    """API endpoint for client-wise closure vs starts chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_client_wise_data(empid, start_date, end_date)
    
    if not data['clients']:
        return jsonify({'error': 'No client data found'})
    print(f"DEBUG - API sending: {data}")

    # Create Plotly traces
    traces = [
        {
            'name': 'Closures',
            'x': data['clients'],
            'y': data['closures'],
            'type': 'bar',
            'marker': {'color': '#2c3e50'},
            'hovertemplate': '<b>%{x}</b><br>Closures: %{y}<extra></extra>'
        },
        {
            'name': 'Starts',
            'x': data['clients'],
            'y': data['starts'],
            'type': 'bar',
            'marker': {'color': '#3498db'},
            'hovertemplate': '<b>%{x}</b><br>Starts: %{y}<extra></extra>'
        }
    ]
    print(f"DEBUG - Traces created: {len(traces)} traces")
    print(f"DEBUG - Trace 0 (Closures): x={traces[0]['x']}, y={traces[0]['y']}")
    print(f"DEBUG - Trace 1 (Starts): x={traces[1]['x']}, y={traces[1]['y']}")
    max_val = max(max(data['closures']), max(data['starts']))
    y_range = [0, max_val + 10]
    layout = {
        'title': {
            
            'font': {'size': 16, 'family': 'Inter, sans-serif'},
            'x': 0.5,
            'xanchor': 'center'
        },
        'height': 400,
        'margin': {'t': 30, 'r': 30, 'b': 250, 'l': 50},
        'barmode': 'group',
        'bargap': 0.4,
        'bargroupgap': 0,
        'xaxis': {
    
    'tickangle': -45,
    'tickfont': {'size': 10},
    'showticklabels': True,
    'categoryorder': 'array',
    'categoryarray': data['clients']
},
        'yaxis': {
    
    'gridcolor': 'rgba(0,0,0,0.1)',
    'range': y_range,
    'tickmode': 'linear',
    'tick0': 0,
    'dtick': max(1, max_val // 10)
},
        'legend': {
    'orientation': 'h',
    'y': -0.5,
    'x': 0.5,
    'xanchor': 'center'
},
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)'
    }
    
    config = {'displayModeBar': False, 'responsive': True}
    
    return jsonify({'traces': traces, 'layout': layout, 'config': config})


def get_client_manager_wise_data(empid, start_date, end_date):
    """Get client manager-wise closure and starts data"""
    connection = get_db_connection()
    try:
        # Get closures by client manager
        closure_query = """
        SELECT `client manager` as manager, COUNT(*) as closures
        FROM closure 
        WHERE `Employee ID` = %s
        """
        closure_params = [str(empid)]
        
        # Get starts by client manager  
        start_query = """
        SELECT client_manager as manager, COUNT(*) as starts
        FROM starts 
        WHERE Employee_ID = %s
        """
        start_params = [str(empid)]
        
        # Add date filters
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
            start_params.extend([start_date, end_date])
        
        closure_query += " GROUP BY `client manager` ORDER BY closures DESC"
        start_query += " GROUP BY client_manager ORDER BY starts DESC"
        
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        # Merge data
        all_managers = set()
        if not closure_df.empty:
            all_managers.update(closure_df['manager'].tolist())
        if not start_df.empty:
            all_managers.update(start_df['manager'].tolist())
        
        closure_dict = dict(zip(closure_df['manager'], closure_df['closures'])) if not closure_df.empty else {}
        start_dict = dict(zip(start_df['manager'], start_df['starts'])) if not start_df.empty else {}
        
        # Sort by total volume
        manager_data = []
        for manager in all_managers:
            if manager:
                closures = closure_dict.get(manager, 0)
                starts = start_dict.get(manager, 0)
                total = closures + starts
                if total > 0:
                    manager_data.append((manager, closures, starts, total))
        
        manager_data.sort(key=lambda x: x[3], reverse=True)
        
        return {
            'managers': [item[0] for item in manager_data],
            'closures': [item[1] for item in manager_data],
            'starts': [item[2] for item in manager_data]
        }
        
    except Exception as e:
        print(f"Client manager data error: {e}")
        return {'managers': [], 'closures': [], 'starts': []}
    finally:
        if connection:
            connection.close()


@app.route('/api/client-manager-wise-data')
def get_client_manager_wise_data_api():
    """API endpoint for client manager-wise closure vs starts chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_client_manager_wise_data(empid, start_date, end_date)
    
    if not data['managers']:
        return jsonify({'error': 'No client manager data found'})
    
    traces = [
        {
            'name': 'Closures',
            'x': data['managers'],
            'y': data['closures'],
            'type': 'bar',
            'marker': {'color': '#e74c3c'},
            'hovertemplate': '<b>%{x}</b><br>Closures: %{y}<extra></extra>'
        },
        {
            'name': 'Starts',
            'x': data['managers'],
            'y': data['starts'],
            'type': 'bar',
            'marker': {'color': '#27ae60'},
            'hovertemplate': '<b>%{x}</b><br>Starts: %{y}<extra></extra>'
        }
    ]
    
    max_val = max(max(data['closures']), max(data['starts']))
    y_max = max_val + max(5, max_val * 0.1)
    
    layout = {
        'title': {
            'font': {'size': 16, 'family': 'Inter, sans-serif'},
            'x': 0.5,
            'xanchor': 'center'
        },
        'height': 400,
        'margin': {'t': 30, 'r': 30, 'b': 300, 'l': 50},
        'barmode': 'group',
        'bargap': 0.4,
        'bargroupgap': 0.15,
        'xaxis': {
    'tickangle': -45,
    'tickfont': {'size': 10},
    'showticklabels': True,
    'type': 'category'
},
        'yaxis': {
            'range': [0, y_max + 10 ],
            'autorange': False
        },
        'legend': {
            'orientation': 'h',
            'y': -1.5,
            'x': 0.5,
            'xanchor': 'center'
        },
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)'
    }
    
    config = {'displayModeBar': False, 'responsive': True}
    
    return jsonify({'traces': traces, 'layout': layout, 'config': config})

def get_weekly_submissions_interviews(empid, start_date, end_date):
    """Get weekly client submissions vs interviews data"""
    connection = get_db_connection()
    try:
        df = get_employee_data(empid, start_date, end_date)
        
        if df.empty:
            return {'weeks': [], 'client_submissions': [], 'interviews': []}
        
        # Convert date and create week numbers
        df['date'] = pd.to_datetime(df['date'])
        df['week'] = df['date'].dt.isocalendar().week
        df['year'] = df['date'].dt.year
        df['week_label'] = 'Week ' + df['week'].astype(str)
        
        # Group by week and sum
        weekly_data = df.groupby(['year', 'week', 'week_label']).agg({
            'client_submissions': 'sum',
            'interviewer_schedules': 'sum'
        }).reset_index().sort_values(['year', 'week'])
        
        return {
            'weeks': weekly_data['week_label'].tolist(),
            'client_submissions': weekly_data['client_submissions'].astype(int).tolist(),
            'interviews': weekly_data['interviewer_schedules'].astype(int).tolist()
        }
        
    except Exception as e:
        print(f"Weekly data error: {e}")
        return {'weeks': [], 'client_submissions': [], 'interviews': []}
    finally:
        if connection:
            connection.close()

@app.route('/api/weekly-submissions-interviews')
def get_weekly_submissions_interviews_api():
    """API endpoint for weekly client submissions vs interviews area chart"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_weekly_submissions_interviews(empid, start_date, end_date)
    
    if not data['weeks']:
        return jsonify({'error': 'No weekly data found'})
    
    traces = [
        {
            'name': 'Interviews',
            'x': data['weeks'],
            'y': data['interviews'],
            'type': 'scatter',
            'mode': 'lines+markers',
            'fill': 'tozeroy',
            'fillcolor': 'rgba(74, 144, 226, 0.3)',
            'line': {'color': '#4a90e2', 'width': 3},
            'marker': {'color': '#4a90e2', 'size': 6},
            'text': data['interviews'],
            'textposition': 'top center',
            'hovertemplate': '<b>%{x}</b><br>Interviews: %{y}<extra></extra>'
        },
        {
            'name': 'Client Submissions',
            'x': data['weeks'],
            'y': data['client_submissions'],
            'type': 'scatter',
            'mode': 'lines+markers',
            'fill': 'tonexty',
            'fillcolor': 'rgba(134, 142, 226, 0.5)',
            'line': {'color': '#868ee2', 'width': 3},
            'marker': {'color': '#868ee2', 'size': 6},
            'text': data['client_submissions'],
            'textposition': 'top center',
            'hovertemplate': '<b>%{x}</b><br>Client Submissions: %{y}<extra></extra>'
        }
    ]
    
    layout = {
        'title': {
            'text': 'Week Wise Client Submissions vs Interviews',
            'font': {'size': 16, 'family': 'Inter, sans-serif'},
            'x': 0.5,
            'xanchor': 'center'
        },
        'height': 350,
        'margin': {'t': 60, 'r': 30, 'b': 200, 'l': 50},
        'xaxis': {
            
            'tickangle': -45,
            'tickfont': {'size': 10}
        },
        'yaxis': {
            
            'rangemode': 'tozero'
        },
        'legend': {
            'orientation': 'h',
            'y': -0.5,
            'x': 0.5,
            'xanchor': 'center'
        },
        'paper_bgcolor': 'rgba(0,0,0,0)',
        'plot_bgcolor': 'rgba(0,0,0,0)'
    }
    
    config = {'displayModeBar': False, 'responsive': True}
    
    return jsonify({'traces': traces, 'layout': layout, 'config': config})


def get_geo_wise_data(empid, start_date, end_date):
    """Get GEO-wise closure and starts data for table"""
    connection = get_db_connection()
    try:
        # Get closures by GEO
        closure_query = """
        SELECT GEO, COUNT(*) as closures
        FROM closure 
        WHERE `Employee ID` = %s
        """
        closure_params = [str(empid)]
        
        # Get starts by GEO  
        start_query = """
        SELECT GEO, COUNT(*) as starts
        FROM starts 
        WHERE Employee_ID = %s
        """
        start_params = [str(empid)]
        
        # Add date filters
        if start_date and end_date:
            closure_query += " AND Date BETWEEN %s AND %s"
            start_query += " AND Start_Date BETWEEN %s AND %s"
            closure_params.extend([start_date, end_date])
            start_params.extend([start_date, end_date])
        
        closure_query += " GROUP BY GEO ORDER BY closures DESC"
        start_query += " GROUP BY GEO ORDER BY starts DESC"
        
        closure_df = pd.read_sql(closure_query, connection, params=closure_params)
        start_df = pd.read_sql(start_query, connection, params=start_params)
        
        # Merge data
        all_geos = set()
        if not closure_df.empty:
            all_geos.update(closure_df['GEO'].tolist())
        if not start_df.empty:
            all_geos.update(start_df['GEO'].tolist())
        
        closure_dict = dict(zip(closure_df['GEO'], closure_df['closures'])) if not closure_df.empty else {}
        start_dict = dict(zip(start_df['GEO'], start_df['starts'])) if not start_df.empty else {}
        
        # Create table data
        geo_data = []
        total_closures = 0
        total_starts = 0
        
        for geo in all_geos:
            if geo:
                closures = closure_dict.get(geo, 0)
                starts = start_dict.get(geo, 0)
                geo_data.append({
                    'geo': geo,
                    'closures': closures,
                    'starts': starts
                })
                total_closures += closures
                total_starts += starts
        
        # Sort by total (closures + starts)
        geo_data.sort(key=lambda x: x['closures'] + x['starts'], reverse=True)
        
        # Add total row
        geo_data.append({
            'geo': 'Total',
            'closures': total_closures,
            'starts': total_starts
        })
        
        return geo_data
        
    except Exception as e:
        print(f"GEO-wise data error: {e}")
        return []
    finally:
        if connection:
            connection.close()


@app.route('/api/employee-date-range')
def get_employee_date_range():
    """Get the full date range for logged-in employee"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    empid = session['user_id']
    connection = get_db_connection()
    
    try:
        query = """
        SELECT 
            MIN(date) as earliest_date,
            MAX(date) as latest_date
        FROM master_table 
        WHERE emp_id = %s
        """
        
        df = pd.read_sql(query, connection, params=[empid])
        
        if df.empty or pd.isna(df.iloc[0]['earliest_date']):
            # No data found, return current date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)
            return jsonify({
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'has_data': False
            })
        
        return jsonify({
            'start_date': df.iloc[0]['earliest_date'].strftime('%Y-%m-%d'),
            'end_date': df.iloc[0]['latest_date'].strftime('%Y-%m-%d'),
            'has_data': True
        })
        
    except Exception as e:
        print(f"Date range error: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        if connection:
            connection.close()


def get_recruiter_rankings(empid, start_date, end_date, view_type='team'):
    """Get recruiter ranking with position tracking and team/company views"""
    connection = get_db_connection()
    
    try:
        # Get user's team
        user_team_query = "SELECT DISTINCT team_name FROM master_table WHERE emp_id = %s LIMIT 1"
        user_team_df = pd.read_sql(user_team_query, connection, params=[empid])
        user_team = user_team_df.iloc[0]['team_name'] if not user_team_df.empty else None
        
        # Base query with team filter or company-wide
        if view_type == 'team' and user_team:
            base_filter = "WHERE team_name = %s"
            filter_params = [user_team]
        else:
            base_filter = "WHERE 1=1"
            filter_params = []
        
        # Current period rankings
        current_query = f"""
        SELECT 
            emp_id, 
            employee_name, 
            team_name,
            COUNT(CASE WHEN closure != '' AND closure != '0' AND closure IS NOT NULL THEN 1 END) as total_closures,
            SUM(COALESCE(client_submissions, 0)) as total_client_submissions,
            SUM(COALESCE(submission, 0)) as total_submissions,
            SUM(COALESCE(interviewer_schedules, 0)) as total_interviews
        FROM master_table 
        {base_filter} AND date BETWEEN %s AND %s
        GROUP BY emp_id, employee_name, team_name
        HAVING SUM(COALESCE(submission, 0)) > 0
        ORDER BY total_closures DESC, total_client_submissions DESC
        """
        
        # Previous month for position change tracking
        from datetime import datetime, timedelta
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        prev_start = (start_dt - timedelta(days=30)).strftime('%Y-%m-%d')
        prev_end = (start_dt - timedelta(days=1)).strftime('%Y-%m-%d')
        
        # Get current and previous rankings
        current_df = pd.read_sql(current_query, connection, params=filter_params + [start_date, end_date])
        
        if current_df.empty:
            return {
                'error': 'No data found for the selected period',
                'rank': 0,
                'total_recruiters': 0,
                'position_change': 0,
                'closures': 0,
                'conversion_rate': 0,
                'avg_closures': 0,
                'avg_conversion': 0,
                'closure_color': '🟡',
                'conversion_color': '🟡',
                'view_type': view_type,
                'team_name': user_team
            }
        
        # Get previous period data for position tracking
        try:
            prev_df = pd.read_sql(current_query, connection, params=filter_params + [prev_start, prev_end])
        except:
            prev_df = pd.DataFrame()
        
        # Add current rankings
        current_df = current_df.reset_index(drop=True)
        current_df['rank'] = range(1, len(current_df) + 1)
        
        # Calculate conversion rates
        current_df['conversion_rate'] = (
            current_df['total_client_submissions'] / 
            current_df['total_submissions'].replace(0, 1) * 100
        ).round(1)
        
        # Calculate position change
        position_change = 0
        if not prev_df.empty:
            prev_df = prev_df.reset_index(drop=True)
            prev_df['prev_rank'] = range(1, len(prev_df) + 1)
            
            # Find user's previous rank
            user_prev = prev_df[prev_df['emp_id'] == empid]
            if not user_prev.empty:
                prev_rank = user_prev.iloc[0]['prev_rank']
                current_rank = current_df[current_df['emp_id'] == empid]['rank'].iloc[0] if not current_df[current_df['emp_id'] == empid].empty else 0
                position_change = prev_rank - current_rank  # Positive = moved up
        
        # Get user data
        user_row = current_df[current_df['emp_id'] == empid]
        if user_row.empty:
            return {
                'error': 'User not found in rankings',
                'rank': 0,
                'total_recruiters': len(current_df),
                'position_change': 0,
                'closures': 0,
                'conversion_rate': 0,
                'avg_closures': round(current_df['total_closures'].mean(), 1),
                'avg_conversion': round(current_df['conversion_rate'].mean(), 1),
                'closure_color': '🟡',
                'conversion_color': '🟡',
                'view_type': view_type,
                'team_name': user_team
            }
            
        user_data = user_row.iloc[0]
        
        # Team/Company averages
        team_stats = {
            'avg_closures': current_df['total_closures'].mean(),
            'avg_conversion': current_df['conversion_rate'].mean(),
            'total_count': len(current_df)
        }
        
        # Performance color indicators
        def get_color(user_val, avg_val):
            if user_val > avg_val * 1.1: return '🟢'  # Green - 10% above avg
            elif user_val < avg_val * 0.9: return '🔴'  # Red - 10% below avg  
            else: return '🟡'  # Yellow - within 10% of average
        
        return {
            'rank': int(user_data['rank']),
            'total_recruiters': len(current_df),
            'position_change': int(position_change),
            'closures': int(user_data['total_closures']),
            'conversion_rate': float(user_data['conversion_rate']),
            'submissions': int(user_data['total_submissions']),
            'avg_closures': round(team_stats['avg_closures'], 1),
            'avg_conversion': round(team_stats['avg_conversion'], 1),
            'closure_color': get_color(user_data['total_closures'], team_stats['avg_closures']),
            'conversion_color': get_color(user_data['conversion_rate'], team_stats['avg_conversion']),
            'view_type': view_type,
            'team_name': user_team or 'Unknown',
            'success': True
        }
        
    except Exception as e:
        print(f"Ranking error: {e}")
        import traceback
        traceback.print_exc()
        return {
            'error': f'Database error: {str(e)}',
            'rank': 0,
            'total_recruiters': 0,
            'position_change': 0,
            'closures': 0,
            'conversion_rate': 0,
            'avg_closures': 0,
            'avg_conversion': 0,
            'closure_color': '🟡',
            'conversion_color': '🟡',
            'view_type': view_type,
            'team_name': 'Unknown'
        }
    finally:
        if connection:
            connection.close()

# API endpoint
@app.route('/api/recruiter-rankings')
def get_recruiter_rankings_api():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date') 
    view_type = request.args.get('view_type', 'team')  # 'team' or 'company'
    empid = session['user_id']
    
    if not start_date or not end_date:
        return jsonify({'error': 'Start date and end date are required'}), 400
    
    data = get_recruiter_rankings(empid, start_date, end_date, view_type)
    return jsonify(data)



def get_team_ranking(empid, start_date, end_date):
    """Get team ranking and average"""
    connection = get_db_connection()
    
    try:
        # Get user's team
        user_team_query = "SELECT DISTINCT team_name FROM master_table WHERE emp_id = %s LIMIT 1"
        user_team_df = pd.read_sql(user_team_query, connection, params=[empid])
        user_team = user_team_df.iloc[0]['team_name'] if not user_team_df.empty else None
        
        if not user_team:
            return {'rank': 1, 'total_members': 1, 'user_closures': 0, 'team_avg': 0}
        
        # Get all team members' closures
        team_query = """
        SELECT emp_id, employee_name,
               SUM(CASE 
                   WHEN closure IS NOT NULL AND closure != '' AND closure != '0' 
                   THEN CAST(REGEXP_REPLACE(closure, '[^0-9.]', '') AS DECIMAL(10,2))
                   ELSE 0 
               END) as total_closures
        FROM master_table 
        WHERE team_name = %s AND date BETWEEN %s AND %s
        GROUP BY emp_id, employee_name
        ORDER BY total_closures DESC
        """
        
        team_df = pd.read_sql(team_query, connection, params=[user_team, start_date, end_date])
        
        if team_df.empty:
            return {'rank': 1, 'total_members': 1, 'user_closures': 0, 'team_avg': 0}
        
        # Find user's rank
        user_rank = team_df[team_df['emp_id'] == empid].index[0] + 1 if not team_df[team_df['emp_id'] == empid].empty else len(team_df)
        user_closures = team_df[team_df['emp_id'] == empid]['total_closures'].iloc[0] if not team_df[team_df['emp_id'] == empid].empty else 0
        team_avg = team_df['total_closures'].mean()


        last_closure_query = """
        SELECT MAX(date) as last_closure_date
        FROM master_table 
        WHERE emp_id = %s AND closure IS NOT NULL AND closure != '' AND closure != '0'
        """

        last_closure_df = pd.read_sql(last_closure_query, connection, params=[empid])
        last_closure_date = last_closure_df.iloc[0]['last_closure_date']

        days_since = None
        if pd.notna(last_closure_date):
            days_since = (datetime.now().date() - last_closure_date).days
        
        return {
        'rank': int(user_rank),
        'total_members': len(team_df),
        'user_closures': int(user_closures),
        'team_avg': round(team_avg, 1),
        'days_since_closure': days_since
    }
        
    except Exception as e:
        print(f"Team ranking error: {e}")
        return {'rank': 1, 'total_members': 1, 'user_closures': 0, 'team_avg': 0}
    finally:
        if connection: connection.close()

# API endpoint
@app.route('/api/team-ranking')
def get_team_ranking_api():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_team_ranking(empid, start_date, end_date)
    return jsonify(data)

@app.route('/api/geo-wise-data')
def get_geo_wise_data_api():
    """API endpoint for GEO-wise closure vs starts table"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    empid = session['user_id']
    
    data = get_geo_wise_data(empid, start_date, end_date)
    
    if not data:
        return jsonify({'error': 'No GEO data found'})
    
    return jsonify({'geo_data': data})



        
if __name__ == '__main__':
    app.run(debug=True)