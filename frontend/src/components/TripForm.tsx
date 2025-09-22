import { useState } from 'react';

const TripForm = ({
  onSubmit
}: {
  onSubmit: (data: {
    current_location: string;
    pickup_location: string;
    drop_off_location: string;
    cycle_used_hours: number;
  }) => void;
}) => {
  const [currentLocation, setCurrentLocation] = useState('');
  const [pickupLocation, setPickupLocation] = useState('');
  const [dropOffLocation, setDropOffLocation] = useState('');
  const [cycleUsedHours, setCycleUsedHours] = useState(0);

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    // Send data to the parent component (App) for API call
    onSubmit({
      current_location: currentLocation,
      pickup_location: pickupLocation,
      drop_off_location: dropOffLocation,
      cycle_used_hours: cycleUsedHours
    });
  };

  return (
    <form onSubmit={handleSubmit}>
      <div>
        <label>Current Location</label>
        <input
          type='text'
          value={currentLocation}
          onChange={(e) => setCurrentLocation(e.target.value)}
        />
      </div>
      <div>
        <label>Pickup Location</label>
        <input
          type='text'
          value={pickupLocation}
          onChange={(e) => setPickupLocation(e.target.value)}
        />
      </div>
      <div>
        <label>Drop-off Location</label>
        <input
          type='text'
          value={dropOffLocation}
          onChange={(e) => setDropOffLocation(e.target.value)}
        />
      </div>
      <div>
        <label>Cycle Hours Used</label>
        <input
          type='number'
          value={cycleUsedHours}
          onChange={(e) => setCycleUsedHours(Number(e.target.value))}
        />
      </div>
      <button type='submit'>Generate Trip</button>
    </form>
  );
};

export default TripForm;

