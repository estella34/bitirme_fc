import sys,subprocess,numpy as np,re
R=48000; C="/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/v2/ses/muzik/"
for ad in sys.argv[1:]:
    x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",C+ad+".mp3","-f","f32le","-ac","2","-ar",str(R),"-"],capture_output=True).stdout,np.float32).reshape(-1,2).astype(float); m=x.mean(1); print(ad,"süre",round(len(x)/R,2))
    h=int(.05*R); e=10*np.log10((m[:len(m)//h*h].reshape(-1,h)**2).mean(1)+1e-9)
    B=[0,6.6,12.3,23.1,35.1,53,69,80.4,88.6,107.1,119.5,136.2,144,148,152]; print(" bölüm dB",[round(10*np.log10(np.mean(10**(e[int(a*20):int(b*20)]/10)) if int(a*20)<len(e) else 1e-9),1) for a,b in zip(B,B[1:])])
    s=np.convolve(e,np.ones(6)/6,"same"); d=[(round(i/20,2),round(s[i+8]-s[i],1)) for i in range(len(s)-8) if s[i+8]-s[i]<-11 and s[i]>-32]; g=[]; [g.append(q) for q in d if not g or q[0]-g[-1][0]>.5]; print(" ani düşüş",g)
    # vuruş: enerji artışı, tempo
    H=256; fr=np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(m,1024)[::H]*np.hanning(1024),axis=1)); o=np.maximum(np.diff(np.log1p(fr*20),axis=0),0).sum(1); f=R/H
    for a,b in ((35,69),(69,80),(107,136)):
        q=o[int(a*f):int(b*f)]; q=q-q.mean(); best=max(((abs(np.sum(q*np.exp(-2j*np.pi*np.arange(len(q))/f*bp/60))),bp) for bp in np.arange(100,140,.05))); ph=np.angle(np.sum(q*np.exp(-2j*np.pi*np.arange(len(q))/f*best[1]/60))); print("  ",a,b,"bpm",round(best[1],2),"ilk vuruş",round(a-ph/(2*np.pi)*60/best[1],3))
