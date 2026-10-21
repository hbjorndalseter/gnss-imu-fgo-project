/* Project-owned diagnostic harness; link against pinned upstream RTKLIB. */
#include "rtklib.h"
int main(int argc, char **argv) {
    obs_t obs={0}; nav_t nav={0}; sta_t sta={0}; gtime_t zero={0};
    int i,j,n,epoch=0; double rr[3],pos[3];
    if(argc!=3) return 2;
    if(!readrnxt(argv[1],1,zero,zero,0,"",&obs,&nav,&sta)) return 3;
    matcpy(rr,sta.pos,3,1);
    if(!readrnxt(argv[2],1,zero,zero,0,"",&obs,&nav,&sta)) return 4;
    sortobs(&obs); uniqnav(&nav);
    ecef2pos(rr,pos);
    printf("sow,sat,code,cn0,x,y,z,clock_s,health,range_m,iono_m,trop_m\n");
    for(i=0;i<obs.n && epoch<30;i+=n,epoch++) {
        double rs[6*MAXOBS],dts[2*MAXOBS],var[MAXOBS]; int svh[MAXOBS];
        for(n=1;i+n<obs.n && n<MAXOBS;n++)
            if(fabs(timediff(obs.data[i+n].time,obs.data[i].time))>0.001) break;
        satposs(obs.data[i].time,obs.data+i,n,&nav,EPHOPT_BRDC,rs,dts,var,svh);
        for(j=0;j<n;j++) if(satsys(obs.data[i+j].sat,NULL)==SYS_GPS && obs.data[i+j].P[0]>0) {
            double e[3],azel[2],range=geodist(rs+j*6,rr,e); satazel(pos,e,azel);
            printf("%.6f,%d,%.6f,%.3f,%.9f,%.9f,%.9f,%.15g,%d,%.9f,%.9f,%.9f\n",
              time2gpst(obs.data[i+j].time,NULL),obs.data[i+j].sat,
              obs.data[i+j].P[0],obs.data[i+j].SNR[0]*0.25,
              rs[j*6],rs[j*6+1],rs[j*6+2],dts[j*2],svh[j],range,
              ionmodel(obs.data[i+j].time,nav.ion_gps,pos,azel),
              tropmodel(obs.data[i+j].time,pos,azel,0.7));
        }
    }
    freeobs(&obs); freenav(&nav,0xff); return 0;
}
