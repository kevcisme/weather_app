"""
Weather Data Reader Utility

A utility class for reading weather data from S3 using boto3.
Designed for use in predictions and ML model development.
"""

import json
import boto3
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import Optional, List


class WeatherDataReader:
    """
    Helper class to read weather data from S3 using boto3.
    
    The data is organized in S3 as:
    - Bronze layer (raw): s3://bucket/samples/YYYY-MM-DD/YYYY-MM-DDTHH-MM-SSZ.json
    - Silver layer (enriched): s3://bucket/silver/YYYY-MM-DD/YYYY-MM-DDTHH-MM-SSZ.json
    
    Example:
        >>> reader = WeatherDataReader(
        ...     bucket="my-weather-bucket",
        ...     bronze_prefix="samples",
        ...     silver_prefix="silver"
        ... )
        >>> # Get last 24 hours of enriched data
        >>> df = reader.get_readings(hours=24, layer="silver")
        >>> # Get specific date range
        >>> df = reader.get_readings_by_date_range(
        ...     start_date="2025-10-01",
        ...     end_date="2025-10-07",
        ...     layer="bronze"
        ... )
    """
    
    def __init__(
        self,
        bucket: str,
        bronze_prefix: str = "samples",
        silver_prefix: str = "silver",
        region: str = "us-west-2"
    ):
        """
        Initialize the WeatherDataReader.
        
        Args:
            bucket: S3 bucket name
            bronze_prefix: Prefix for raw data (default: "samples")
            silver_prefix: Prefix for enriched data (default: "silver")
            region: AWS region (default: "us-west-2")
        """
        self.bucket = bucket
        self.bronze_prefix = bronze_prefix.rstrip("/")
        self.silver_prefix = silver_prefix.rstrip("/")
        self.region = region
        self.s3_client = boto3.client('s3', region_name=region)
    
    def _list_objects(self, prefix: str) -> List[str]:
        """
        List all objects in S3 with the given prefix.
        
        Args:
            prefix: S3 prefix to list
            
        Returns:
            List of S3 keys
        """
        keys = []
        paginator = self.s3_client.get_paginator('list_objects_v2')
        
        try:
            for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
                if 'Contents' in page:
                    for obj in page['Contents']:
                        keys.append(obj['Key'])
        except Exception as e:
            print(f"Error listing objects with prefix {prefix}: {e}")
        
        return keys

    def _read_single_json_file(self, key: str) -> pd.DataFrame:
        """
        Read a single JSON file with robust error handling.

        Args:
            key: S3 key to the JSON file

        Returns:
            DataFrame with the JSON data, or empty DataFrame if reading fails
        """
        try:
            # Get the object from S3
            response = self.s3_client.get_object(Bucket=self.bucket, Key=key)
            file_content = response['Body'].read().decode('utf-8')

            # Parse the JSON
            parsed_json = json.loads(file_content)

            # Handle different JSON structures
            if isinstance(parsed_json, dict):
                # Single JSON object - convert to single-row DataFrame
                return pd.DataFrame([parsed_json])
            elif isinstance(parsed_json, list):
                # List of JSON objects - convert directly
                if len(parsed_json) > 0 and isinstance(parsed_json[0], dict):
                    return pd.DataFrame(parsed_json)
                else:
                    # List of scalar values - skip
                    return pd.DataFrame()
            else:
                # Scalar value - skip
                return pd.DataFrame()

        except json.JSONDecodeError as e:
            print(f"Note: {key} is not valid JSON: {e}")
            return pd.DataFrame()
        except Exception as e:
            print(f"Note: Could not read {key}: {e}")
            return pd.DataFrame()

    def get_readings(
        self,
        hours: int = 24,
        layer: str = "silver"
    ) -> pd.DataFrame:
        """
        Get weather readings from the last N hours.
        
        Args:
            hours: Number of hours to look back (default: 24)
            layer: "bronze" or "silver" (default: "silver")
            
        Returns:
            DataFrame with weather readings sorted by timestamp
        """
        now = datetime.now(timezone.utc)
        cutoff_time = now - timedelta(hours=hours)
        
        # Generate dates to check
        dates = []
        current = cutoff_time
        while current <= now:
            date_str = current.strftime("%Y-%m-%d")
            if date_str not in dates:
                dates.append(date_str)
            current += timedelta(days=1)
        
        return self.get_readings_by_dates(dates, layer, cutoff_time)
    
    def get_readings_by_dates(
        self,
        dates: List[str],
        layer: str = "silver",
        cutoff_time: Optional[datetime] = None
    ) -> pd.DataFrame:
        """
        Get weather readings for specific dates.

        Args:
            dates: List of date strings in YYYY-MM-DD format
            layer: "bronze" or "silver" (default: "silver")
            cutoff_time: Optional datetime to filter readings after this time

        Returns:
            DataFrame with weather readings sorted by timestamp
        """
        prefix = self.silver_prefix if layer == "silver" else self.bronze_prefix
        all_data = []

        for date in dates:
            try:
                # List all JSON files in the date directory
                date_prefix = f"{prefix}/{date}/"
                keys = self._list_objects(date_prefix)

                if not keys:
                    print(f"Note: No files found in {date_prefix}")
                    continue

                # Filter for .json files only
                json_keys = [k for k in keys if k.endswith('.json')]

                if not json_keys:
                    print(f"Note: No JSON files found in {date_prefix}")
                    continue

                # Read all JSON files for this date
                for key in json_keys:
                    try:
                        df = self._read_single_json_file(key)

                        if df is not None and not df.empty:
                            all_data.append(df)

                    except Exception as e:
                        print(f"Note: Could not read {key}: {e}")
                        continue

            except Exception as e:
                print(f"Note: Could not list files for date {date}: {e}")
                continue

        if not all_data:
            return pd.DataFrame()

        # Combine all dataframes
        combined_df = pd.concat(all_data, ignore_index=True)

        # Convert timestamp to datetime
        combined_df['timestamp'] = pd.to_datetime(
            combined_df['ts'],
            format='ISO8601',
            utc=True
        )

        # Filter by cutoff time if provided
        if cutoff_time:
            combined_df = combined_df[combined_df['timestamp'] >= cutoff_time]

        # Sort by timestamp
        combined_df = combined_df.sort_values('timestamp').reset_index(drop=True)

        return combined_df
    
    def get_readings_by_date_range(
        self,
        start_date: str,
        end_date: str,
        layer: str = "silver"
    ) -> pd.DataFrame:
        """
        Get weather readings for a specific date range.
        
        Args:
            start_date: Start date in YYYY-MM-DD format (inclusive)
            end_date: End date in YYYY-MM-DD format (inclusive)
            layer: "bronze" or "silver" (default: "silver")
            
        Returns:
            DataFrame with weather readings sorted by timestamp
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        
        dates = []
        current = start
        while current <= end:
            dates.append(current.strftime("%Y-%m-%d"))
            current += timedelta(days=1)
        
        return self.get_readings_by_dates(dates, layer)
    
    def get_latest_reading(self, layer: str = "silver") -> Optional[dict]:
        """
        Get the most recent weather reading.
        
        Args:
            layer: "bronze" or "silver" (default: "silver")
            
        Returns:
            Dictionary with the latest reading, or None if no data found
        """
        df = self.get_readings(hours=48, layer=layer)
        
        if df.empty:
            return None
        
        # Get the row with the latest timestamp
        latest_row = df.loc[df['timestamp'].idxmax()]
        
        return latest_row.to_dict()
    
    def get_daily_aggregates(
        self,
        start_date: str,
        end_date: str,
        layer: str = "silver"
    ) -> pd.DataFrame:
        """
        Get daily aggregated statistics for a date range.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            layer: "bronze" or "silver" (default: "silver")
            
        Returns:
            DataFrame with daily min/max/mean/std statistics
        """
        df = self.get_readings_by_date_range(start_date, end_date, layer)
        
        if df.empty:
            return pd.DataFrame()
        
        # Extract date from timestamp
        df['date'] = df['timestamp'].dt.date
        
        # Identify numeric columns for aggregation
        numeric_cols = df.select_dtypes(include=['number']).columns
        
        # Group by date and calculate statistics
        daily_stats = df.groupby('date')[numeric_cols].agg(['min', 'max', 'mean', 'std'])
        
        return daily_stats.reset_index()
    
    def list_available_dates(self, layer: str = "silver") -> List[str]:
        """
        List all available dates with data in the specified layer.

        Args:
            layer: "bronze" or "silver" (default: "silver")

        Returns:
            List of date strings in YYYY-MM-DD format
        """
        prefix = self.silver_prefix if layer == "silver" else self.bronze_prefix

        try:
            # List all objects with the prefix
            keys = self._list_objects(prefix + "/")

            # Extract unique dates from paths
            dates = set()
            for key in keys:
                # Extract date from path like: prefix/YYYY-MM-DD/...
                parts = key.split('/')
                for part in parts:
                    if len(part) == 10 and part.count('-') == 2:
                        try:
                            datetime.strptime(part, "%Y-%m-%d")
                            dates.add(part)
                        except ValueError:
                            continue

            return sorted(list(dates))

        except Exception as e:
            print(f"Error listing dates: {e}")
            return []
