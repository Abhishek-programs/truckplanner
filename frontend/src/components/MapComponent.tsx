import React, { useEffect, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import api from '../services/api';
import { useQuery } from 'react-query';

interface Stop {
  lat: number;
  lng: number;
  type: string;
  name: string;
}

interface RouteData {
  stops: Stop[];
  geometry: GeoJSON.FeatureCollection;
}

interface TripResponse {
  id: number;
  stops: Stop[];
  geometry: GeoJSON.FeatureCollection;
}

interface MapComponentProps {
  tripId: number | null;
}

const MapComponent: React.FC<MapComponentProps> = ({ tripId }) => {
  const [routeData, setRouteData] = useState<RouteData | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  const { data } = useQuery<TripResponse>(
    ['tripDetails', tripId],
    () => api.get(`/trips/${tripId}`).then((res) => res.data),
    { enabled: tripId !== null }
  );

  useEffect(() => {
    if (data) {
      setRouteData(data);
    }
  }, [data]);

  const myAPIKey = import.meta.env.VITE_GEOAPIFY_KEY;

  useEffect(() => {
    if (!routeData || !mapContainerRef.current) return;

    const fromPoint = routeData.stops[0];
    const toPoint = routeData.stops[routeData.stops.length - 1];

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: `https://maps.geoapify.com/v1/styles/klokantech-basic/style.json?apiKey=${myAPIKey}`,
      center: [fromPoint.lng, fromPoint.lat],
      zoom: 14
    });

    map.addControl(new maplibregl.NavigationControl());
    mapRef.current = map;

    // Pickup marker
    new maplibregl.Marker({ color: 'green' })
      .setLngLat([fromPoint.lng, fromPoint.lat])
      .setPopup(
        new maplibregl.Popup().setText(fromPoint.name || 'Pickup Location')
      )
      .addTo(map);

    // Drop-off marker
    new maplibregl.Marker({ color: 'red' })
      .setLngLat([toPoint.lng, toPoint.lat])
      .setPopup(
        new maplibregl.Popup().setText(toPoint.name || 'Drop-off Location')
      )
      .addTo(map);

    // Fuel stop markers
    routeData.stops.forEach((stop, index) => {
      if (
        stop.type === 'fuel' &&
        index !== 0 &&
        index !== routeData.stops.length - 1
      ) {
        new maplibregl.Marker({ color: 'orange' })
          .setLngLat([stop.lng, stop.lat])
          .setPopup(new maplibregl.Popup().setText(stop.name || 'Fuel Stop'))
          .addTo(map);
      }
    });

    // Full route line: from → fuel(s) → drop-off
    const coordinates = routeData.stops.map((s) => [s.lng, s.lat]);
    const routeGeoJSON: GeoJSON.Feature<GeoJSON.LineString> = {
      type: 'Feature',
      geometry: { type: 'LineString', coordinates },
      properties: {}
    };

    map.on('load', () => {
      map.addSource('route', { type: 'geojson', data: routeGeoJSON });
      map.addLayer({
        id: 'route-layer',
        type: 'line',
        source: 'route',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#6084eb', 'line-width': 6 }
      });
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [routeData]);

  const zoomToPickup = () => {
    if (!routeData || !mapRef.current) return;
    const pickup = routeData.stops[0];
    mapRef.current.flyTo({
      center: [pickup.lng, pickup.lat],
      zoom: 16,
      essential: true
    });
  };

  const zoomToDropoff = () => {
    if (!routeData || !mapRef.current) return;
    const dropoff = routeData.stops[routeData.stops.length - 1];
    mapRef.current.flyTo({
      center: [dropoff.lng, dropoff.lat],
      zoom: 16,
      essential: true
    });
  };

  return (
    <div style={{ position: 'relative' }}>
      <div ref={mapContainerRef} style={{ height: '500px', width: '100%' }} />
      <div style={{ position: 'absolute', top: 10, left: 10, zIndex: 1 }}>
        <button onClick={zoomToPickup} style={{ marginRight: '8px' }}>
          Zoom to Pickup
        </button>
        <button onClick={zoomToDropoff}>Zoom to Drop-off</button>
      </div>
    </div>
  );
};

export default MapComponent;

