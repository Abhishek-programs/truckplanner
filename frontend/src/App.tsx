import { useState } from 'react';
import { useMutation } from 'react-query';
import TripForm from './components/TripForm';
import MapComponent from './components/MapComponent';
import api from './services/api';

const App = () => {
  const [tripId, setTripId] = useState<number | null>(null);

  const { mutate: createTrip } = useMutation<
    { id: number },
    unknown,
    {
      current_location: string;
      pickup_location: string;
      drop_off_location: string;
      cycle_used_hours: number;
    }
  >(
    async (tripDetails) => {
      const response = await api.post('/trips/', tripDetails);
      return response.data;
    },
    {
      onSuccess: (data) => {
        setTripId(data.id); // Set tripId to display map and logs
      }
    }
  );

  const handleFormSubmit = (tripDetails: {
    current_location: string;
    pickup_location: string;
    drop_off_location: string;
    cycle_used_hours: number;
  }) => {
    createTrip(tripDetails);
  };

  return (
    <div>
      <h1>Truck Planner App</h1>
      <TripForm onSubmit={handleFormSubmit} />
      {tripId && (
        <>
          <MapComponent tripId={tripId} />
          <div>{/* Display logs here */}</div>
        </>
      )}
    </div>
  );
};

export default App;

