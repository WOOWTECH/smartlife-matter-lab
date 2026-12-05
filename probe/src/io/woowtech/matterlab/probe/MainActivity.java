package io.woowtech.matterlab.probe;
import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.net.nsd.NsdManager;
import android.net.nsd.NsdServiceInfo;
import android.net.wifi.WifiManager;
import android.widget.TextView;
import org.json.JSONObject;
import org.json.JSONArray;
import java.io.*;
import java.net.*;
import java.util.*;
public class MainActivity extends Activity {
 private final JSONObject result=new JSONObject();
 private NsdManager manager;
 private WifiManager.MulticastLock lock;
 private NsdManager.DiscoveryListener listener;
 private synchronized void set(String key,Object value){try{result.put(key,value);save();}catch(Exception ignored){}}
 private synchronized void save(){try(FileOutputStream f=openFileOutput("probe.json",MODE_PRIVATE)){f.write(result.toString(2).getBytes("UTF-8"));}catch(Exception ignored){}}
 @Override public void onCreate(Bundle state){
  super.onCreate(state);TextView text=new TextView(this);text.setText("Testing host TCP and mDNS for 25 seconds.\nThis is NOT a Smart Life pairing test.");setContentView(text);
  set("host_tcp",false);set("mdns_discovered",false);set("mdns_resolved",false);set("completed",false);set("started_elapsed_ms",android.os.SystemClock.elapsedRealtime());set("smart_life_pairing","not_run");
  try{JSONArray addresses=new JSONArray();Enumeration<NetworkInterface> ifs=NetworkInterface.getNetworkInterfaces();while(ifs.hasMoreElements()){NetworkInterface ni=ifs.nextElement();Enumeration<InetAddress> as=ni.getInetAddresses();while(as.hasMoreElements()){InetAddress a=as.nextElement();JSONObject v=new JSONObject();v.put("interface",ni.getName());v.put("address",a.getHostAddress());v.put("ipv6",a instanceof Inet6Address);v.put("link_local",a.isLinkLocalAddress());addresses.put(v);}}set("addresses",addresses);}catch(Exception e){set("address_error",e.toString());}
  new Thread(()->{try{HttpURLConnection c=(HttpURLConnection)new URL("http://10.0.2.2:18888/").openConnection();c.setConnectTimeout(5000);c.setReadTimeout(5000);BufferedReader r=new BufferedReader(new InputStreamReader(c.getInputStream()));set("host_tcp","WOOW_MATTER_LAB_HOST_OK".equals(r.readLine()));c.disconnect();}catch(Exception e){set("host_tcp_error",e.toString());}}).start();
  new Thread(()->{try(DatagramSocket udp=new DatagramSocket()){udp.setSoTimeout(6000);byte[] payload="WOOW_IPV6_UDP".getBytes("UTF-8");udp.send(new DatagramPacket(payload,payload.length,InetAddress.getByName("fec0::2"),18889));byte[] buf=new byte[128];DatagramPacket reply=new DatagramPacket(buf,buf.length);udp.receive(reply);set("ipv6_udp_host_alias",new String(reply.getData(),0,reply.getLength(),"UTF-8").equals("WOOW_IPV6_UDP"));}catch(Exception e){set("ipv6_udp_host_alias",false);set("ipv6_udp_error",e.toString());}}).start();
  try{
   WifiManager wifi=(WifiManager)getApplicationContext().getSystemService(WIFI_SERVICE);lock=wifi.createMulticastLock("woow-mdns-probe");lock.setReferenceCounted(false);lock.acquire();
   manager=(NsdManager)getSystemService(NSD_SERVICE);
   listener=new NsdManager.DiscoveryListener(){
    public void onDiscoveryStarted(String t){set("discovery_started",true);}
    public void onStartDiscoveryFailed(String t,int c){set("discovery_start_error",c);}
    public void onStopDiscoveryFailed(String t,int c){set("discovery_stop_error",c);}
    public void onDiscoveryStopped(String t){}
    public void onServiceLost(NsdServiceInfo i){}
    public void onServiceFound(NsdServiceInfo i){if(!i.getServiceName().startsWith("WOOW-Matter-Lab"))return;set("mdns_discovered",true);manager.resolveService(i,new NsdManager.ResolveListener(){public void onResolveFailed(NsdServiceInfo s,int c){set("resolve_error",c);}public void onServiceResolved(NsdServiceInfo s){set("mdns_resolved",true);set("resolved_host",s.getHost().getHostAddress());set("resolved_port",s.getPort());new Thread(()->{try{HttpURLConnection c=(HttpURLConnection)new URL("http://"+s.getHost().getHostAddress()+":"+s.getPort()+"/").openConnection();c.setConnectTimeout(5000);c.setReadTimeout(5000);BufferedReader r=new BufferedReader(new InputStreamReader(c.getInputStream()));set("resolved_service_tcp","WOOW_MATTER_LAB_HOST_OK".equals(r.readLine()));c.disconnect();}catch(Exception e){set("resolved_service_tcp",false);set("resolved_service_error",e.toString());}}).start();}});}
   };manager.discoverServices("_matterlab._tcp.",NsdManager.PROTOCOL_DNS_SD,listener);
  }catch(Exception e){set("mdns_error",e.toString());}
  new Handler(getMainLooper()).postDelayed(()->{set("completed_elapsed_ms",android.os.SystemClock.elapsedRealtime());set("completed",true);try{manager.stopServiceDiscovery(listener);}catch(Exception ignored){}if(lock!=null&&lock.isHeld())lock.release();},25000);
 }
}
