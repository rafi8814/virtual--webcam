package com.phonecam;
import android.app.Activity;
import android.graphics.*;
import android.hardware.Camera;
import android.os.*;
import android.widget.*;
import android.view.*;
import android.graphics.drawable.GradientDrawable;
import java.io.*;
import java.net.*;
import java.util.*;

public class Main extends Activity {
  Camera cam; int id=0, w=1280, h=720, q=75, zoom=0; boolean torch=false, visible=false;
  volatile byte[] jpg; volatile int seq=0; final Object lock=new Object();
  ServerSocket server; String pin; TextureView view; TextView status, ipText; int clients=0; volatile float pinch=1; volatile int dev=0, so=90; volatile boolean front=false;
  int dp(int v){return (int)(v*getResources().getDisplayMetrics().density);}
  TextView text(LinearLayout p,String s,int size,int color){
    TextView t=new TextView(this); t.setText(s); t.setTextSize(size); t.setTextColor(color); t.setGravity(Gravity.CENTER); p.addView(t,-1,-2); return t;
  }
  Button button(LinearLayout p,String s,Runnable r){
    final Runnable run=r; Button b=new Button(this); b.setText(s); b.setTextColor(-1); b.setAllCaps(false);
    GradientDrawable g=new GradientDrawable(); g.setColor(0xFF141416); g.setCornerRadius(dp(14)); b.setBackground(g);
    b.setOnClickListener(new View.OnClickListener(){public void onClick(View x){run.run();}});
    LinearLayout.LayoutParams l=new LinearLayout.LayoutParams(0,dp(54),1); l.setMargins(dp(5),dp(5),dp(5),dp(5)); p.addView(b,l); return b;
  }
  void ui(){
    getWindow().setStatusBarColor(0xFF000000); getWindow().setNavigationBarColor(0xFF000000);
    final FrameLayout root=new FrameLayout(this); root.setBackgroundColor(0xFF000000);
    LinearLayout c=new LinearLayout(this); c.setOrientation(1); c.setPadding(dp(16),dp(16),dp(16),dp(16));
    text(c,"Virtual Webcam",24,-1); status=text(c,"● Waiting for PC",14,0xFF888888);
    FrameLayout box=new FrameLayout(this); view=new TextureView(this);
    box.addView(view,new FrameLayout.LayoutParams(dp(240),dp(320),Gravity.CENTER));
    c.addView(box,new LinearLayout.LayoutParams(-1,0,1));
    final TextView zt=text(c,"Pinch to zoom  \u00b7  1.0x",13,0xFF888888);
    box.setBackgroundColor(0xFF000000); box.setClipToOutline(true);
    final ScaleGestureDetector sg=new ScaleGestureDetector(this,new ScaleGestureDetector.SimpleOnScaleGestureListener(){
      public boolean onScale(ScaleGestureDetector d){
        pinch=Math.max(1f,Math.min(4f,pinch*d.getScaleFactor()));
        view.setScaleX(pinch); view.setScaleY(pinch);
        zt.setText(String.format(Locale.US,"Pinch to zoom  \u00b7  %.1fx",pinch)); return true;
      }});
    box.setOnTouchListener(new View.OnTouchListener(){public boolean onTouch(View x,MotionEvent e){sg.onTouchEvent(e); return true;}});
    ipText=text(c,"IP  "+ips(),20,-1); text(c,"PIN  "+pin,28,0xFF2F81F7); 
    LinearLayout bar=new LinearLayout(this); c.addView(bar,-1,-2);
    final View black=new View(this); black.setBackgroundColor(0xFF000000); black.setVisibility(8);
    button(bar,"Flip camera",new Runnable(){public void run(){id=1-id; open();}});
    button(bar,"Torch",new Runnable(){public void run(){torch=!torch; open();}});
    button(bar,"Screen off",new Runnable(){public void run(){black.setVisibility(0);}});
    black.setOnClickListener(new View.OnClickListener(){public void onClick(View x){black.setVisibility(8);}});
    root.addView(c); root.addView(black); setContentView(root);
    view.setSurfaceTextureListener(new TextureView.SurfaceTextureListener(){
      public void onSurfaceTextureAvailable(SurfaceTexture s,int a,int b){open();}
      public boolean onSurfaceTextureDestroyed(SurfaceTexture s){close(); return true;}
      public void onSurfaceTextureSizeChanged(SurfaceTexture s,int a,int b){}
      public void onSurfaceTextureUpdated(SurfaceTexture s){}
    });
  }
  void count(final int d){runOnUiThread(new Runnable(){public void run(){
    clients+=d; status.setText(clients>0?"● Connected to PC":"● Waiting for PC"); status.setTextColor(clients>0?0xFF3FB950:0xFF888888);
  }});}

  public void onCreate(Bundle b){
    super.onCreate(b);
    getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    pin=String.valueOf(1000+new java.security.SecureRandom().nextInt(9000));
    ui();
    new OrientationEventListener(this){public void onOrientationChanged(int a){if(a>=0)dev=(a+45)/90*90%360;}}.enable();
    if(Build.VERSION.SDK_INT>=23 && checkSelfPermission("android.permission.CAMERA")!=0)
      requestPermissions(new String[]{"android.permission.CAMERA"},1);
    new Thread(new Runnable(){public void run(){serve();}}).start();
  }
  protected void onResume(){super.onResume(); visible=true; ipText.setText("IP  "+ips()); open();}
  protected void onPause(){visible=false; close(); super.onPause();}
  protected void onDestroy(){try{server.close();}catch(Exception e){} super.onDestroy();}
  public void onRequestPermissionsResult(int r,String[] p,int[] g){open();}

  String ips(){
    String s="";
    try{for(NetworkInterface n:Collections.list(NetworkInterface.getNetworkInterfaces()))
      for(InetAddress a:Collections.list(n.getInetAddresses()))
        if(a instanceof Inet4Address && !a.isLoopbackAddress()) s+=a.getHostAddress()+"  ";
    }catch(Exception e){}
    return s.length()==0?"Turn on Wi-Fi":s;
  }
  synchronized void close(){
    if(cam!=null){cam.setPreviewCallbackWithBuffer(null); cam.stopPreview(); cam.release(); cam=null;}
  }
  synchronized void open(){
    close(); if(!visible || !view.isAvailable())return;
    try{
      cam=Camera.open(id<Camera.getNumberOfCameras()?id:0);
      Camera.Parameters p=cam.getParameters();
      Camera.Size best=null;
      for(Camera.Size s:p.getSupportedPreviewSizes())
        if(best==null || Math.abs(s.width*s.height-w*h)<Math.abs(best.width*best.height-w*h)) best=s;
      final int pw=best.width, ph=best.height;
      p.setPreviewSize(pw,ph); p.setPreviewFormat(ImageFormat.NV21);
      List<String> f=p.getSupportedFocusModes();
      if(f!=null && f.contains("continuous-video")) p.setFocusMode("continuous-video");
      List<String> fl=p.getSupportedFlashModes();
      if(fl!=null && fl.contains("torch")) p.setFlashMode(torch?"torch":"off");
      if(p.isZoomSupported()) p.setZoom(p.getMaxZoom()*zoom/100);
      cam.setParameters(p);
      cam.setPreviewTexture(view.getSurfaceTexture());
      Camera.CameraInfo ci=new Camera.CameraInfo(); Camera.getCameraInfo(id<Camera.getNumberOfCameras()?id:0,ci);
      so=ci.orientation; front=ci.facing==1;
      cam.setDisplayOrientation(ci.facing==1?(360-ci.orientation)%360:ci.orientation);
      int vh=((View)view.getParent()).getHeight();
      if(vh>0){ViewGroup.LayoutParams lp=view.getLayoutParams(); lp.height=vh; lp.width=vh*ph/pw; view.setLayoutParams(lp);}
      for(int i=0;i<3;i++) cam.addCallbackBuffer(new byte[pw*ph*3/2]);
      cam.setPreviewCallbackWithBuffer(new Camera.PreviewCallback(){
        public void onPreviewFrame(byte[] d,Camera c){
          ByteArrayOutputStream o=new ByteArrayOutputStream();
          new YuvImage(d,ImageFormat.NV21,pw,ph,null).compressToJpeg(new Rect(0,0,pw,ph),q,o);
          synchronized(lock){jpg=o.toByteArray(); seq++; lock.notifyAll();}
          c.addCallbackBuffer(d);
        }});
      cam.startPreview();
    }catch(Exception e){close();}
  }
  void serve(){
    try{
      server=new ServerSocket(8080);
      while(true){
        final Socket s=server.accept();
        new Thread(new Runnable(){public void run(){client(s);}}).start();
      }
    }catch(Exception e){}
  }
  void client(Socket s){
    try{
      s.setSoTimeout(5000);
      String line=new BufferedReader(new InputStreamReader(s.getInputStream())).readLine();
      String url=line.split(" ")[1];
      final Map<String,String> m=new HashMap<String,String>();
      String[] u=url.split("\\?",2);
      if(u.length>1) for(String kv:u[1].split("&")){String[] x=kv.split("=",2); if(x.length>1)m.put(x[0],x[1]);}
      OutputStream o=s.getOutputStream();
      if(!pin.equals(m.get("k"))){o.write("HTTP/1.0 403 Forbidden\r\n\r\n".getBytes());}
      else if(u[0].equals("/set")){
        runOnUiThread(new Runnable(){public void run(){
          id=num(m,"cam",id); w=num(m,"w",w); h=num(m,"h",h);
          q=Math.max(20,Math.min(95,num(m,"q",q))); zoom=Math.max(0,Math.min(100,num(m,"zoom",zoom)));
          torch=num(m,"torch",torch?1:0)==1; open();
        }});
        o.write("HTTP/1.0 200 OK\r\n\r\nOK".getBytes());
      } else {
        o.write("HTTP/1.0 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=f\r\n\r\n".getBytes());
        int last=-1;
        count(1);
        try{
        while(!server.isClosed()){
          byte[] j;
          synchronized(lock){ if(seq==last) lock.wait(1000); if(seq==last)continue; last=seq; j=jpg; }
          o.write(("--f\r\nContent-Type: image/jpeg\r\nX-Rotate: "+(front?(so-dev+360)%360:(so+dev)%360)+"\r\nX-Zoom: "+(int)(pinch*100)+"\r\nContent-Length: "+j.length+"\r\n\r\n").getBytes());
          o.write(j); o.write("\r\n".getBytes()); o.flush();
        }
        }finally{count(-1);}
      }
    }catch(Exception e){} finally{try{s.close();}catch(Exception e){}}
  }
  static int num(Map<String,String> m,String k,int d){try{return Integer.parseInt(m.get(k));}catch(Exception e){return d;}}
}
