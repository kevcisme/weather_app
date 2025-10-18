"use client"

import { PredictionResponse } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { format } from "date-fns";
import { TrendingUp } from "lucide-react";

interface PredictionsChartProps {
  data: PredictionResponse | null;
  isLoading?: boolean;
}

export function PredictionsChart({ data, isLoading }: PredictionsChartProps) {
  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-primary" />
            <CardTitle>24-Hour Temperature Forecast</CardTitle>
          </div>
          <CardDescription>Loading predictions...</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="animate-pulse h-96 bg-muted rounded" />
        </CardContent>
      </Card>
    );
  }

  if (!data || !data.predictions || data.predictions.length === 0) {
    return (
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-primary" />
            <CardTitle>24-Hour Temperature Forecast</CardTitle>
          </div>
          <CardDescription>
            {data?.error || "No predictions available yet. Predictions are being backfilled."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="rounded-lg border border-dashed p-8 text-center text-muted-foreground">
            <p className="text-sm">
              Temperature predictions will appear here once the backfill is complete.
            </p>
            <p className="text-xs mt-2">
              Check back later or wait for predictions to be generated.
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  // Transform data for the chart
  const chartData = data.predictions.map((pred) => ({
    time: format(new Date(pred.predicted_timestamp), "MMM d HH:mm"),
    fullTime: format(new Date(pred.predicted_timestamp), "MMM d, yyyy HH:mm"),
    temp_f: Math.round(pred.predicted_temp_f * 10) / 10,
    temp_c: Math.round(pred.predicted_temp_c * 10) / 10,
    hour_offset: pred.hour_offset,
  }));

  // Get prediction metadata
  const predictionTime = data.prediction_timestamp 
    ? format(new Date(data.prediction_timestamp), "MMM d, yyyy HH:mm")
    : "Unknown";
  
  const modelVersion = data.model_version || "Unknown";
  const isBackfilled = data.backfilled ? " (Backfilled)" : "";

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <TrendingUp className="h-5 w-5 text-primary" />
          <CardTitle>24-Hour Temperature Forecast</CardTitle>
        </div>
        <CardDescription>
          Prediction from {predictionTime}{isBackfilled}
          {modelVersion && (
            <span className="ml-2 text-xs">• Model: {modelVersion}</span>
          )}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={400}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
            <XAxis 
              dataKey="time" 
              tick={{ fontSize: 12 }}
              interval="preserveStartEnd"
              className="text-muted-foreground"
            />
            <YAxis 
              tick={{ fontSize: 12 }}
              className="text-muted-foreground"
              label={{ value: '°F', angle: -90, position: 'insideLeft' }}
              domain={['dataMin - 1', 'dataMax + 1']}
            />
            <Tooltip 
              contentStyle={{ 
                backgroundColor: 'hsl(var(--popover))',
                border: '1px solid hsl(var(--border))',
                borderRadius: '0.5rem',
              }}
              formatter={(value: number, name: string) => {
                if (name === 'Predicted Temperature (°F)') {
                  return [value.toFixed(1) + ' °F', name];
                }
                return [value, name];
              }}
              labelFormatter={(label, payload) => {
                if (payload && payload[0]) {
                  return payload[0].payload.fullTime;
                }
                return label;
              }}
            />
            <Legend />
            <Line 
              type="monotone" 
              dataKey="temp_f" 
              stroke="hsl(var(--chart-5))" 
              name="Predicted Temperature (°F)"
              strokeWidth={3}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
            />
          </LineChart>
        </ResponsiveContainer>
        
        {/* Summary Stats */}
        <div className="mt-6 grid grid-cols-3 gap-4 border-t pt-4">
          <div className="text-center">
            <p className="text-xs text-muted-foreground">Current Prediction</p>
            <p className="text-lg font-semibold">
              {chartData[0]?.temp_f.toFixed(1)}°F
            </p>
          </div>
          <div className="text-center">
            <p className="text-xs text-muted-foreground">24h High</p>
            <p className="text-lg font-semibold text-orange-600">
              {Math.max(...chartData.map(d => d.temp_f)).toFixed(1)}°F
            </p>
          </div>
          <div className="text-center">
            <p className="text-xs text-muted-foreground">24h Low</p>
            <p className="text-lg font-semibold text-blue-600">
              {Math.min(...chartData.map(d => d.temp_f)).toFixed(1)}°F
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

