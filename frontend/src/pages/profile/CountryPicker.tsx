import { useState } from 'react';
import { Button } from '../../components/Button';
import { TextField } from '../../components/TextField';
import { countryName, searchCountries } from './countries';
import styles from './ProfilePage.module.css';

interface CountryPickerProps {
  label: string;
  chosen: readonly string[];
  onChange: (codes: string[]) => void;
}

export default function CountryPicker({ label, chosen, onChange }: CountryPickerProps) {
  const [query, setQuery] = useState('');
  function addCountry(code: string) {
    onChange([...chosen, code]);
    setQuery('');
  }
  function removeCountry(index: number) {
    const codes = [...chosen];
    codes.splice(index, 1);
    onChange(codes);
  }
  return (
    <div>
      <TextField
        label={label}
        type="search"
        hint="Search by name, then pick from the list."
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter') event.preventDefault();
        }}
      />
      <ul className={styles.matches} aria-label="Matching countries">
        {searchCountries(query, chosen).map((code) => (
          <li key={code}>
            <Button variant="secondary" onClick={() => addCountry(code)}>
              {countryName(code)}
            </Button>
          </li>
        ))}
      </ul>
      <ul className={styles.chosen} aria-label="Chosen countries">
        {chosen.map((code, index) => (
          <li key={code}>
            <Button
              variant="secondary"
              aria-label={`Remove ${countryName(code)}`}
              onClick={() => removeCountry(index)}
            >
              {countryName(code)} ×
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
