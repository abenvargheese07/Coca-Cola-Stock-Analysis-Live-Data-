import { useState } from 'react';
import axios from 'axios';
import './App.css';

function App() {
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState('idle'); // idle, uploading, processing, complete
  const [taskId, setTaskId] = useState(null);
  const [stems, setStems] = useState(null);

  const handleFileChange = (e) => {
    setFile(e.target.files[0]);
  };

  const uploadAndProcess = async () => {
    if (!file) return;
    
    setStatus('uploading');
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await axios.post('http://127.0.0.1:8000/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      
      setTaskId(res.data.task_id);
      setStatus('processing');
      pollStatus(res.data.task_id);

    } catch (err) {
      console.error(err);
      setStatus('error');
    }
  };

  const pollStatus = async (id) => {
    const interval = setInterval(async () => {
      try {
        const res = await axios.get(`http://127.0.0.1:8000/result/${id}`);
        
        if (res.data.status === 'complete') {
          clearInterval(interval);
          setStatus('complete');
          setStems(res.data.result.stems);
        }
      } catch (err) {
        console.error("Polling error", err);
        clearInterval(interval);
        setStatus('error');
      }
    }, 3000); 
  };

  return (
    <div className="studio-container">
      <h1>AI Sonic Splitter</h1>
      
      <div className="upload-zone">
        <input type="file" onChange={handleFileChange} accept=".mp3,.wav" />
      </div>

      <button 
        onClick={uploadAndProcess} 
        disabled={!file || status === 'uploading' || status === 'processing'}
      >
        {status === 'idle' ? 'Start Separation' : 
         status === 'uploading' ? 'Uploading...' : 
         status === 'processing' ? 'Processing...' : 'Complete'}
      </button>

      {status === 'processing' && (
        <div className="loader-container">
          <div className="loader"></div>
          <p style={{marginTop: '10px', fontSize: '0.9rem', color: '#b3b3b3'}}>
            Engine is separating tracks...
          </p>
        </div>
      )}

      {status === 'complete' && stems && (
        <div className="results">
          <h3 style={{marginBottom: '1rem'}}>Ready for Download</h3>
          {Object.entries(stems).map(([name, url]) => (
            <div key={name} className="stem-row">
              <span className="stem-name">{name.toUpperCase()}</span>
              <a href={url} target="_blank" rel="noopener noreferrer" className="stem-link">
                DOWNLOAD
              </a>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default App;