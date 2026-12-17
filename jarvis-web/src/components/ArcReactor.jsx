import './ArcReactor.css';

export default function ArcReactor({ status, label, onClick }) {

  return (
    <button type="button" className={`arc-reactor-container ${status}`} onClick={onClick} aria-label={label} title={label}>
      <div className="arc-reactor-hud">
        {/* Core Ring Pulsing Outer */}
        <svg className="hud-svg" viewBox="0 0 200 200">
          {/* Outer tech circles with rotation */}
          <circle className="hud-ring outer-dashed" cx="100" cy="100" r="95" />
          <circle className="hud-ring outer-dotted" cx="100" cy="100" r="88" />
          <circle className="hud-ring outer-ticks" cx="100" cy="100" r="80" />
          <circle className="hud-ring outer-solid" cx="100" cy="100" r="74" />
          
          {/* The 10 Electromagnetic Coils */}
          <g className="arc-coils-group">
            {Array.from({ length: 10 }).map((_, i) => (
              <g key={i} transform={`rotate(${i * 36} 100 100)`}>
                {/* Copper coil block */}
                <rect x="93" y="32" width="14" height="18" rx="2" className="arc-coil" />
                {/* Coil brackets/wiring details */}
                <path d="M 91 38 L 109 38 M 91 44 L 109 44" className="arc-coil-wire" />
                <path d="M 100 50 L 100 68" className="arc-coil-spoke" />
              </g>
            ))}
          </g>
          
          {/* Inner ring elements */}
          <circle className="hud-ring inner-solid" cx="100" cy="100" r="62" />
          <circle className="hud-ring inner-dashed" cx="100" cy="100" r="54" />
          <circle className="hud-ring inner-ticks" cx="100" cy="100" r="48" />

          {/* Center Core details */}
          <g className="core-assembly">
            {/* The main bright power core */}
            <circle className="hud-core" cx="100" cy="100" r="32" />
            <circle className="hud-core-glow" cx="100" cy="100" r="24" />
            
            {/* Iconic Inner Triangle detail */}
            <polygon points="100,82 116,109 84,109" className="hud-core-triangle" />
            
            {/* Core center node */}
            <circle className="hud-core-node" cx="100" cy="100" r="8" />
          </g>
        </svg>

        {/* HUD Info Text overlay */}
        <div className="hud-info">
          <div className="hud-label">JARVIS SYSTEM</div>
          <div className="hud-value">{status.replaceAll('_', ' ').toUpperCase()}</div>
        </div>
      </div>
    </button>
  );
}
