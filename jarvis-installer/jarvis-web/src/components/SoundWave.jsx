import './SoundWave.css';

export default function SoundWave({ isActive, theme }) {
  const barsCount = 25;
  const bars = Array.from({ length: barsCount });

  return (
    <div className={`soundwave-container ${isActive ? 'active' : ''} theme-${theme}`}>
      {bars.map((_, idx) => {
        // Generate random delays for organic wave movement
        const delay = (idx % 5) * 0.15;
        const baseHeight = 10 + (idx % 4) * 8; // organic looking static waves
        return (
          <div 
            key={idx} 
            className="soundwave-bar" 
            style={{ 
              animationDelay: `${delay}s`,
              height: isActive ? undefined : `${baseHeight}px`
            }}
          />
        );
      })}
    </div>
  );
}
