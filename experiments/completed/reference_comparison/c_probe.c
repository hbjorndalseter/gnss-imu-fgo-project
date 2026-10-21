/* Access upstream static routines without vendoring or changing upstream code. */
#include "pntpos.c"
int main(int argc,char **argv) {
 obs_t obs={0};nav_t nav={0};sta_t sta={0};gtime_t zero={0};
 double receiver[3];int wanted[96],nw=0,i,n,ep=0,q;FILE *selection,*measure,*solution;
 prcopt_t opt=prcopt_default;
 if(argc!=6)return 2;
 selection=fopen(argv[3],"r");if(!selection)return 3;
 while(nw<96&&fscanf(selection,"%d",&wanted[nw])==1)nw++;
 fclose(selection);if(!nw)return 4;
 if(!readrnxt(argv[1],1,zero,zero,0,"-GL1C",&obs,&nav,&sta))return 5;
 matcpy(receiver,sta.pos,3,1);
 if(!readrnxt(argv[2],1,zero,zero,0,"",&obs,&nav,&sta))return 6;
 sortobs(&obs);uniqnav(&nav);
 opt.navsys=SYS_GPS;opt.elmin=10*D2R;opt.ionoopt=IONOOPT_BRDC;opt.tropopt=TROPOPT_SAAS;
 measure=fopen(argv[4],"wx");solution=fopen(argv[5],"wx");if(!measure||!solution)return 7;
 fprintf(measure,"epoch,sow,sat,used,raw_code,corrected_code,x,y,z,vx,vy,vz,clock,drift,doppler,range,iono,trop,residual,variance,elevation,rate_residual_zero\n");
 fprintf(solution,"epoch,sow,accepted,x,y,z,clock_m,ns,reason,controlled_solved,cx,cy,cz,cclock,velocity_solved,vx,vy,vz,clock_rate,velocity_count\n");
 for(i=0;i<obs.n;i+=n,ep++) {
  obsd_t gps[MAXOBS];int count=0,j,k,ns,nv,row=0,svh[MAXOBS],vsat[MAXOBS],vc=0,vok=0,cok=0;
  double rs[MAXOBS*6],dts[MAXOBS*2],vare[MAXOBS],v[MAXOBS+4],H[NX*(MAXOBS+4)],var[MAXOBS+4],azel[MAXOBS*2],resp[MAXOBS],x[NX]={0};
  double cx[NX]={0},dx[NX],Q[NX*NX],h4[4*(MAXOBS+4)],vel[4]={0};
  sol_t sol={0};char msg[256]="";int accepted,selected=0;
  for(n=1;i+n<obs.n&&n<MAXOBS;n++)if(fabs(timediff(obs.data[i+n].time,obs.data[i].time))>0.001)break;
  for(q=0;q<nw;q++)if(wanted[q]==ep)selected=1;
  if(!selected)continue;
  for(j=0;j<n;j++)if(satsys(obs.data[i+j].sat,NULL)==SYS_GPS&&obs.data[i+j].code[0]==CODE_L1C)gps[count++]=obs.data[i+j];
  satposs(obs.data[i].time,gps,count,&nav,EPHOPT_BRDC,rs,dts,vare,svh);
  matcpy(x,receiver,3,1);
  rescode(1,gps,count,rs,dts,vare,svh,&nav,x,&opt,v,H,var,azel,vsat,resp,&ns);
  for(j=0;j<count;j++) {
   double e[3],pos[3],r=0,ion=0,trp=0,vi,vt,vm,P=0,vr=0,oneH[4];int one;
   if(vsat[j]) {
    r=geodist(rs+j*6,receiver,e);ecef2pos(receiver,pos);
    ionocorr(gps[j].time,&nav,gps[j].sat,pos,azel+j*2,opt.ionoopt,&ion,&vi);
    tropcorr(gps[j].time,&nav,pos,azel+j*2,opt.tropopt,&trp,&vt);
    P=prange(gps+j,&nav,azel+j*2,1,&opt,&vm);
   }
   one=resdop(gps+j,1,rs+j*6,dts+j*2,&nav,receiver,vel,azel+j*2,vsat+j,&vr,oneH);
   fprintf(measure,"%d,%.6f,%d,%d,%.9f,%.9f,%.9f,%.9f,%.9f,%.12f,%.12f,%.12f,%.15g,%.15g,%.12f,%.9f,%.9f,%.9f,%.9f,%.9f,%.12f,%.12f\n",ep,time2gpst(gps[j].time,NULL),gps[j].sat,vsat[j],gps[j].P[0],P,rs[j*6],rs[j*6+1],rs[j*6+2],rs[j*6+3],rs[j*6+4],rs[j*6+5],dts[j*2],dts[j*2+1],gps[j].D[0],r,ion,trp,resp[j],vsat[j]?var[row++]:0,azel[j*2+1],one?vr:0);
  }
  /* RTKLIB residual/LS primitives, equal code weights, same header cold seed.
     This controlled solve deliberately omits native weighting/acceptance. */
  matcpy(cx,receiver,3,1);
  for(k=0;k<15;k++) {
   nv=rescode(1,gps,count,rs,dts,vare,svh,&nav,cx,&opt,v,H,var,azel,vsat,resp,&ns)-3;
   if(nv<4)break;
   for(j=0;j<nv;j++)for(q=0;q<4;q++)h4[q+j*4]=H[q+j*NX];
   if(lsq(h4,v,4,nv,dx,Q))break;
   for(q=0;q<4;q++)cx[q]+=dx[q];
   if(norm(dx,4)<1e-3){cok=1;break;}
  }
  /* Restore common header mask for standalone Doppler, retaining clock rate. */
  rescode(1,gps,count,rs,dts,vare,svh,&nav,x,&opt,v,H,var,azel,vsat,resp,&ns);
  for(k=0;k<15;k++) {
   vc=resdop(gps,count,rs,dts,&nav,receiver,vel,azel,vsat,v,h4);
   if(vc<4||lsq(h4,v,4,vc,dx,Q))break;
   for(q=0;q<4;q++)vel[q]+=dx[q];
   if(norm(dx,4)<1e-6){vok=1;break;}
  }
  for(k=0;k<3;k++)sol.rr[k]=receiver[k];
  accepted=estpos(gps,count,rs,dts,vare,svh,&nav,&opt,&sol,azel,vsat,resp,msg);
  fprintf(solution,"%d,%.6f,%d,%.9f,%.9f,%.9f,%.9f,%d,%s,%d,%.9f,%.9f,%.9f,%.9f,%d,%.12f,%.12f,%.12f,%.12f,%d\n",ep,time2gpst(obs.data[i].time,NULL),accepted,sol.rr[0],sol.rr[1],sol.rr[2],sol.dtr[0]*CLIGHT,sol.ns,msg,cok,cx[0],cx[1],cx[2],cx[3],vok,vel[0],vel[1],vel[2],vel[3],vc);
 }
 fclose(measure);fclose(solution);freeobs(&obs);freenav(&nav,0xff);return 0;
}
