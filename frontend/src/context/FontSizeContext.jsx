import React, { createContext, useContext, useEffect, useState } from 'react';

const STORAGE_KEY = 'nm-font-size';
const VALID_SIZES = ['small', 'medium', 'large'];

const FontSizeContext = createContext(undefined);

export function FontSizeProvider({ children, defaultSize = 'medium' }) {
  const [fontSize, setFontSizeState] = useState(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    return VALID_SIZES.includes(stored) ? stored : defaultSize;
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-font-size', fontSize);
    localStorage.setItem(STORAGE_KEY, fontSize);
  }, [fontSize]);

  const setFontSize = (size) => {
    if (VALID_SIZES.includes(size)) {
      setFontSizeState(size);
    }
  };

  return (
    <FontSizeContext.Provider value={{ fontSize, setFontSize }}>
      {children}
    </FontSizeContext.Provider>
  );
}

export function useFontSize() {
  const context = useContext(FontSizeContext);
  if (!context) {
    throw new Error('useFontSize must be used within FontSizeProvider');
  }
  return context;
}
