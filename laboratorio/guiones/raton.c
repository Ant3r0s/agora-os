/* Ratón de mentira para el escritorio de pruebas. fd 3: el de KWin. Órdenes por la entrada: m dx dy | c botón | k tecla (baja) | l tecla (sube) */
#include <libei.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
int main(void){struct ei*ei=ei_new_sender(NULL);ei_configure_name(ei,"caja");if(ei_setup_backend_fd(ei,3)){puts("mal");return 1;}
 struct ei_device*mv=NULL,*bt=NULL,*kb=NULL;char line[200];int n=1,ready=0;struct pollfd p[2]={{ei_get_fd(ei),POLLIN,0},{0,POLLIN,0}};
 for(;;){ei_dispatch(ei);struct ei_event*e;while((e=ei_get_event(ei))){int t=ei_event_get_type(e);
   if(t==EI_EVENT_SEAT_ADDED)ei_seat_bind_capabilities(ei_event_get_seat(e),EI_DEVICE_CAP_POINTER,EI_DEVICE_CAP_BUTTON,EI_DEVICE_CAP_KEYBOARD,NULL);
   if(t==EI_EVENT_DEVICE_RESUMED){struct ei_device*d=ei_event_get_device(e);ei_device_start_emulating(d,n++);if(ei_device_has_capability(d,EI_DEVICE_CAP_POINTER))mv=ei_device_ref(d);if(ei_device_has_capability(d,EI_DEVICE_CAP_BUTTON))bt=ei_device_ref(d);if(ei_device_has_capability(d,EI_DEVICE_CAP_KEYBOARD))kb=ei_device_ref(d);if(mv&&bt&&!ready){ready=1;puts("listo");fflush(stdout);}}
   if(t==EI_EVENT_DISCONNECT)return 2;ei_event_unref(e);}
  p[1].events=ready?POLLIN:0;poll(p,2,1000);
  if(ready&&(p[1].revents&(POLLIN|POLLHUP))){if(!fgets(line,200,stdin))return 0;double x,y;unsigned b;
   if(sscanf(line,"m %lf %lf",&x,&y)==2){ei_device_pointer_motion(mv,x,y);ei_device_frame(mv,ei_now(ei));}
   else if(sscanf(line,"d %u",&b)==1||sscanf(line,"u %u",&b)==1){ei_device_button_button(bt,b,line[0]=='d');ei_device_frame(bt,ei_now(ei));}
   else if(kb&&(sscanf(line,"k %u",&b)==1||sscanf(line,"l %u",&b)==1)){ei_device_keyboard_key(kb,b,line[0]=='k');ei_device_frame(kb,ei_now(ei));}
   else if(sscanf(line,"c %u",&b)==1){ei_device_button_button(bt,b,true);ei_device_frame(bt,ei_now(ei));ei_dispatch(ei);usleep(60000);ei_device_button_button(bt,b,false);ei_device_frame(bt,ei_now(ei));}}}
}
