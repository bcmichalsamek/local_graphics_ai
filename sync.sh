>list.html
# for f in {fuj,ava,scifi}_* ; do rsync -av $f root@tony.cz:/srv/www/htdocs/feed/$f.png; echo "<img src=\"$f.png\"/><p/>" >>list.html ; echo "$f<p/>" >>list.html; done
for f in *_*.png ; do rsync -av $f root@tony.cz:/srv/www/htdocs/feed/$f; echo "<img src=\"$f\"/><p/>" >>list.html ;  echo "$f<p/>" >>list.html ; done
scp list.html root@tony.cz:/srv/www/htdocs/feed/list3.html
