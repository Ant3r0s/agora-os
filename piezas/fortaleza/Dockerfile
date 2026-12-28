FROM kalilinux/kali-rolling@sha256:cfd1eff8ffa42665ba7f0d3aa34669f9d9e76cecddc8b01ab0c1117c8f6c6a30
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl jq nmap dnsutils whois iproute2 iputils-ping \
    netcat-openbsd traceroute tcpdump python3 python3-venv git file procps less nano \
    && rm -rf /var/lib/apt/lists/*
RUN for binary in /usr/bin/nmap /usr/lib/nmap/nmap; do \
      if [ -f "$binary" ]; then setcap -r "$binary" 2>/dev/null || true; fi; done
ENV LANG=C.UTF-8 TERM=xterm-256color
WORKDIR /work
CMD ["sleep", "infinity"]
