import React, { useEffect, useState } from 'react';
import maplibregl from 'maplibre-gl';
import { useQuery } from 'react-query';
import api from '../services/api';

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
  const [mapInstance, setMapInstance] = useState<maplibregl.Map | null>(null);

  const { data, isLoading, error } = useQuery<TripResponse>(
    ['tripDetails', tripId],
    () => api.get(`/trips/${tripId}`).then((res) => res.data),
    {
      enabled: tripId !== null
    }
  );

  useEffect(() => {
    if (data) {
      setRouteData(data); // Set the route data when it's fetched
    }
  }, [data]);

  useEffect(() => {
    if (routeData) {
      // Initialize the MapLibre map with Geoapify style
      const map = new maplibregl.Map({
        container: 'map', // Container ID for the map
        style: `https://maps.geoapify.com/v1/styles/osm-bright/style.json?apiKey=${
          import.meta.env.VITE_GEOAPIFY_KEY
        }`, // Geoapify Tile URL
        center: [routeData.stops[0].lng, routeData.stops[0].lat], // Set view to the first stop's coordinates
        zoom: 13 // Initial zoom level
      });

      map.on('load', () => {
        if (routeData.geometry) {
          // Add GeoJSON route layer to the map
          map.addSource('route', {
            type: 'geojson',
            data: routeData.geometry // Route geometry
          });

          map.addLayer({
            id: 'route',
            type: 'line',
            source: 'route',
            paint: {
              'line-color': '#0000FF',
              'line-width': 4
            }
          });
        }

        // Add markers for each stop (pickup, dropoff, etc.)
        routeData.stops.forEach((stop) => {
          new maplibregl.Marker()
            .setLngLat([stop.lng, stop.lat])
            .setPopup(
              new maplibregl.Popup().setHTML(`${stop.type}: ${stop.name}`)
            )
            .addTo(map);
        });

        // Add marker for the start location (current location)
        const startLocation = routeData.stops[0]; // Assuming the first stop is the start location
        new maplibregl.Marker({ color: 'green' }) // Use a different color for the start marker
          .setLngLat([startLocation.lng, startLocation.lat])
          .setPopup(
            new maplibregl.Popup().setHTML(`Start: ${startLocation.name}`)
          )
          .addTo(map);

        // Add marker for the end location (drop-off)
        const endLocation = routeData.stops[routeData.stops.length - 1]; // Assuming the last stop is the drop-off location
        new maplibregl.Marker({ color: 'red' }) // Use a different color for the end marker
          .setLngLat([endLocation.lng, endLocation.lat])
          .setPopup(new maplibregl.Popup().setHTML(`End: ${endLocation.name}`))
          .addTo(map);

        // Fit the map to include all markers
        const bounds = new maplibregl.LngLatBounds();
        routeData.stops.forEach((stop) => bounds.extend([stop.lng, stop.lat]));
        map.fitBounds(bounds, { padding: 20 });

        setMapInstance(map); // Store map instance
      });

      return () => {
        if (mapInstance) {
          mapInstance.remove(); // Clean up the map instance on component unmount
        }
      };
    }
  }, [routeData]);

  // Function to zoom to a specific marker (pickup or drop-off)
  const zoomToMarker = (lat: number, lng: number) => {
    if (mapInstance) {
      mapInstance.flyTo({
        center: [lng, lat], // Set the zoom center to the marker location
        zoom: 14, // Zoom in a little more to focus on the marker
        speed: 1.5,
        curve: 1,
        easing(t) {
          return t;
        }
      });
    }
  };

  // Fix marker misplacement when zooming in and out
  useEffect(() => {
    if (mapInstance && routeData) {
      // Zooming to the first stop
      const startLocation = routeData.stops[0];
      mapInstance.flyTo({
        center: [startLocation.lng, startLocation.lat], // Start location as the center
        zoom: 13, // Initial zoom level
        speed: 1.5
      });
    }
  }, [routeData, mapInstance]);

  if (isLoading) return <div>Loading...</div>;
  if (error) return <div>Error loading trip data</div>;

  return (
    <>
      <div style={{ position: 'relative', width: '100%', height: '500px' }}>
        <div
          id='map'
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0
          }}
        />
      </div>
      {routeData && (
        <div style={{ marginTop: '20px' }}>
          <button
            onClick={() =>
              zoomToMarker(routeData.stops[0].lat, routeData.stops[0].lng)
            }
          >
            Zoom to Pickup
          </button>
          <button
            onClick={() =>
              zoomToMarker(
                routeData.stops[routeData.stops.length - 1].lat,
                routeData.stops[routeData.stops.length - 1].lng
              )
            }
          >
            Zoom to Drop-off
          </button>
        </div>
      )}
    </>
  );
};

export default MapComponent;

